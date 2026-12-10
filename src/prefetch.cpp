#include "prefetch.h"
#include "headers.h"
#include "memory.h"
#include "queue.h"
#include <stdexcept>
#include <cstdlib>
#include <string>

// Hari: dispatch order switch, read once from the environment.
// SEACACHE_LPT=1: longest first (LPT). SEACACHE_LPT=2: shortest first (SPT, a control). unset: FIFO
int lptMode = [] {
  const char *v = std::getenv("SEACACHE_LPT");
  if (v == nullptr) return 0;
  if (std::string(v) == "1") return 1;
  if (std::string(v) == "2") return 2;
  if (std::string(v) == "3") return 3; // ablation: LPT for rows only
  if (std::string(v) == "4") return 4; // ablation: LPT for fibers only
  if (std::string(v) == "5") return 5; // rows: fewest missing fibers first
  if (std::string(v) == "6") return 6; // mode 5 plus slots reserved for fully arrived rows
  return 0;
}();
ReadyFiberQueue readyFibers;

void ReadyFiberQueue::push(const FiberArgs &args) {
  long long key = 0;
  if (lptMode == 1 || lptMode == 4) key = currsizeB[args.fiber]; // longest first
  if (lptMode == 2) key = -currsizeB[args.fiber]; // shortest first
  heap.push(Entry{key, nextSeq++, args});
}
// Holds fibers waiting for reduction in max concurrent multiply.
// The concurrent multiply is meant to simulate a limited number of writeback registers being available.
// One A fiber has to have one writeback register so the intermediate results of C can be stored somewhere.
std::unordered_map<int, std::vector<FiberArgs>> fibersWaitingToStart;
int currentII = 0;
int conccurrentMultiplyCount = 0;
// Hari: SEACACHE_MAX_MULT overrides the concurrent-multiply limit (writeback registers), default 32
int maxConcurrentMultiply = [] {
  const char *v = std::getenv("SEACACHE_MAX_MULT");
  return v != nullptr ? std::atoi(v) : 32;
}();
// Hari: mode 6, the last SEACACHE_RESERVE writeback slots (default 8) only go to rows whose fibers have all arrived
int slotReserve = [] {
  const char *v = std::getenv("SEACACHE_RESERVE");
  return v != nullptr ? std::atoi(v) : 8;
}();
// can a row that has not started take a writeback slot now? arrived = how many of its fibers are here.
// modes other than 6: only when a slot is free, the old rule
bool canAdmitRow(const FiberArgs &a, long long arrived) {
  if (conccurrentMultiplyCount >= maxConcurrentMultiply) return false;
  if (lptMode != 6) return true;
  bool complete = arrived >= *a.completedFiberCount;
  return complete || conccurrentMultiplyCount < maxConcurrentMultiply - slotReserve;
}
long long aFetchCount = 0;
long long bFetchCount = 0;

// pran: [fix] true while a prefetchA is scheduled or waiting for DRAM space.
// without it every finished row started another prefetchA chain, so many ran at once
bool prefetchPending = false;

// reset prefetch values at start of new tile
void initPrefetch() {
    currentII = 0;
    prefetchPending = false;
    tileFinishing = false;
    wakePrefetcher();
}

// wake the prefetcher, unless it's already scheduled
void wakePrefetcher(long long delay) {
    if (prefetchPending) return;
    prefetchPending = true;
    schedule(prefetchA, {}, delay);
}

void prefetchA(std::any any) {
    prefetchPending = false;
    int initialII = currentII;

    // need to prefetch the next ii+prefetchsize+1
    if (prefetchNow >= prefetchSize) return;

    int prefetchCount = 0;
    // schedule prefetch for up to dramChannels
    for (; prefetchNow < prefetchSize && currentII < iii && currentII < (initialII + dramChannels); currentII++) {
        if (TI + currentII > I)
        break;

        prefetchRowNow = TI + currentII;
        // channel queue is full: run again when it has space
        if (!canSendToDRAM(prefetchRowNow)) {
            prefetchPending = true;
            waitForDRAMSpace(prefetchRowNow, prefetchA, {}, delayPrefetch);
            break;
        }

        // return 0 if can't prefetch that row now
        if (!prefetchrow(prefetchRowNow)) {
        break;
        }

        prefetchCount++; aFetchCount++;
        sendToDRAM(DRAMRequest{A_ROW, prefetchRowNow, currsizeA[prefetchRowNow] * 3.0, false, simTime});
    }

    // Confirm there was space before prefetching again
    // pran: [todo] even empty rows adds to prefetchCount, and that can cause waiting for extra cycles of delay for no reason, I think
    if (prefetchCount) wakePrefetcher(prefetchCount); // prefetchCount cycles to prefetch prefetchCount As
}

void getBFibers(std::any any) {
    RowInfo info = std::any_cast<RowInfo>(any);
    for(;info.fetchedFiberIndex < info.fibers.size(); info.fetchedFiberIndex++) {
        int fiber = info.fibers[info.fetchedFiberIndex];
        bFetchCount++;
        auto args = FiberArgs{info.row, fiber, info.cDramWords, simTime, info.completedFiberCount, info.hasIncrementedConcurrentCount};
        args.isInBankQueue = false;
        requestFiber(args);
    }

    aFetchCount--;
}

// dram returned A fiber so now bet B fibers for A
void fiberAReady(std::any any) {
    FiberArgs args = std::any_cast<FiberArgs>(any);
    RowInfo info = startRowGust(args.row);
    if (!info.fibers.size()) {
        aFetchCount--;
        attemptFinish(-1);
        return;
    }

    info.fetchedFiberIndex = 0;
    info.row = args.row;
    int* fiberCount = new(int);
    *fiberCount = info.fibers.size();
    info.completedFiberCount = fiberCount;
    bool* hasIncremented = new(bool);
    *hasIncremented = false;
    info.hasIncrementedConcurrentCount = hasIncremented;
    stallA += simTime - args.requestInitTime;
    stallACount++;

    // schedule later to account for accessing A from cache. Dont model contention with B cache
    schedule(getBFibers, info, info.aSramCycles);
}

// dram returned B fiber so try to multiply
void fiberBReady(std::any any) {
    FiberArgs args = std::any_cast<FiberArgs>(any);
    stallB += simTime - args.requestInitTime;
    stallBCount++;
    args.bReadyTime = simTime;
    bool found = false;
    for (int pe = 0; pe < PEcnt; pe++) {
        // Find PE ready to execute multiply
        long long arrived = 1;
        auto w = fibersWaitingToStart.find(args.row);
        if (w != fibersWaitingToStart.end()) arrived += (long long)w->second.size();
        if (peReady(pe) && (*args.hasIncrementedConcurrentCount || canAdmitRow(args, arrived))) {
            if (!*args.hasIncrementedConcurrentCount) {
                conccurrentMultiplyCount++;
                *args.hasIncrementedConcurrentCount = true;
            }
            peFiberReady(PEArgs{args, pe});
            // If fibers were wating, add to readyFibers then wake PEs
            if (fibersWaitingToStart.find(args.row) != fibersWaitingToStart.end()) {
                for (const auto &waiting : fibersWaitingToStart[args.row]) readyFibers.push(waiting);
                fibersWaitingToStart.erase(args.row);
                wakeAllIdlePes();
            }
            found = true;
            break;
        }
    }
    bFetchCount--;
    // If no pe found put in queue of waiting pes
    if (!found) {
        if (*args.hasIncrementedConcurrentCount) readyFibers.push(args);
        else fibersWaitingToStart[args.row].push_back(args);
    }
}

void fiberCDone(std::any any) {
    DRAMRequest req = std::any_cast<DRAMRequest>(any);
    stallC += simTime - req.requestInitTime;
    stallCCount++;
}
