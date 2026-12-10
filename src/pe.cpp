#include "pe.h"
#include "headers.h"
#include "cache.h"
#include "memory.h"
#include "prefetch.h"
#include "queue.h"
#include "statistics.h"

#include <deque>
#include <algorithm>

struct PE {
  int row;
  bool multiplying;
  long long waitStart;     // when it started waiting, for the stall stats
};
std::vector<PE> pes;

std::vector<long long> peBusy, peStallA, peStallB, peIdle, peDoneAt;
std::vector<long long> peBlockedC; // Hari: done multiplying but blocked on the C writeback

long long stallA = 0, stallB = 0, stallC = 0;
long long delayPrefetch = 0, delayBFetch = 0, delayWriteback = 0, delayMultiply = 0;
// how many A rows / B fibers / C rows the stalls above add up, to print averages
long long stallACount = 0, stallBCount = 0, stallCCount = 0;

// pran: set once the tile's finishCalculate is scheduled. attemptFinish can be reached from several
// events in the same cycle, and a second finishCalculate would run the next tiles twice
bool tileFinishing = false;

// how many times the adaptive prefetch size was updated
long long prefetchAdjustments = 0;

// Hari: tile barrier stat. when each PE last finished a fiber, and the total barrier idle:
// time PEs spent done with their last fiber in a tile, waiting for the slowest PE to finish the tile
extern long long tileStartTime;
extern long long eventCalCycle, lastTileEnd; // Hari: time inside tiles, and when the last tile ended
std::vector<long long> peLastFinish;
long long barrierIdle = 0;

// Hari: idle split. PE time spent idle while work is waiting but blocked by the concurrent-multiply
// limit. Measured over time: after each event we note how many PEs are idle while that blocking
// holds, and that count stays the same until the next event
long long limitBlockedIdle = 0;
long long idleSnapTime = 0;
int idleSnapCount = 0;

void peIdleBeforeEvent(long long t) {
  limitBlockedIdle += (t - idleSnapTime) * idleSnapCount;
}

void peIdleAfterEvent() {
  idleSnapTime = simTime;
  idleSnapCount = 0;
  if (readyFibers.empty() && (fibersWaitingToStart.empty() == false) &&
      maxConcurrentMultiply <= conccurrentMultiplyCount) {
    for (int i = 0; i < PEcnt; i++) {
      if (pes[i].multiplying == false) idleSnapCount++;
    }
  }
}

void initPEs() {
  pes.assign(PEcnt, PE());
  peBusy.assign(PEcnt, 0);
  peStallA.assign(PEcnt, 0);
  peStallB.assign(PEcnt, 0);
  peIdle.assign(PEcnt, 0);
  peDoneAt.assign(PEcnt, 0);
  peBlockedC.assign(PEcnt, 0);
  peLastFinish.assign(PEcnt, 0);
  barrierIdle = 0;
  limitBlockedIdle = 0;
  idleSnapTime = 0;
  idleSnapCount = 0;
  stallA = stallB = stallC = 0;
  stallACount = stallBCount = stallCCount = 0;
  delayPrefetch = delayBFetch = delayWriteback = delayMultiply = 0;
  prefetchAdjustments = 0;
}

bool peReady(int pe) {
  return !pes[pe].multiplying;
}

void wakeAllIdlePes() {
  for(int i = 0; i < PEcnt; ++i) {
    // pran: scheduled, not called directly. peTakeRow can call wakeAllIdlePes again, so direct calls
    // nested inside each other. peTakeRow skips PEs that got a fiber in the meantime
    if (!pes[i].multiplying) schedule(peTakeRow, i);
  }
}

// check if any fibers are waiting in queue. If not, go idle
void peTakeRow(std::any any) {
  int pe = std::any_cast<int>(any);
  if (pes[pe].multiplying) return;

  if (readyFibers.empty() && (fibersWaitingToStart.empty() || (maxConcurrentMultiply <= conccurrentMultiplyCount))) {
    pes[pe].multiplying = false;
    peStartWaiting(pe); // Hari: bookkeeping, PE idle, nothing ready
    attemptFinish(-1);
    return;
  }

  FiberArgs args;
  if (!readyFibers.empty()) {
    args = readyFibers.front(); readyFibers.pop();
    peFiberReady(PEArgs{args, pe});
  } else {
    auto beginIter = fibersWaitingToStart.begin();
    // Hari: LPT starts the waiting row with the most ready work first, SPT the one with the least
    // (ties: lowest row id). FIFO (default) keeps .begin(), the old behavior
    if (lptMode == 1 || lptMode == 2 || lptMode == 3) {
      bool first = true;
      long long bestWork = 0;
      for (auto it = fibersWaitingToStart.begin(); it != fibersWaitingToStart.end(); ++it) {
        long long work = 0;
        for (const auto &f : it->second) work += currsizeB[f.fiber];
        bool better = (lptMode == 2) ? (work < bestWork) : (work > bestWork);
        if (first || better || (work == bestWork && it->first < beginIter->first)) {
          first = false;
          bestWork = work;
          beginIter = it;
        }
      }
    }
    // Hari: mode 5, start the waiting row with the fewest fibers still missing (it can finish and free
    // its writeback slot soonest); ties: most ready work, then lowest row id. A row not started yet has
    // multiplied nothing, so *completedFiberCount is still its total fiber count
    if (lptMode == 5 || lptMode == 6) {
      bool first = true;
      long long bestMissing = 0, bestWork = 0;
      for (auto it = fibersWaitingToStart.begin(); it != fibersWaitingToStart.end(); ++it) {
        long long missing = *it->second[0].completedFiberCount - (long long)it->second.size();
        long long work = 0;
        for (const auto &f : it->second) work += currsizeB[f.fiber];
        bool better = missing < bestMissing || (missing == bestMissing && work > bestWork) ||
                      (missing == bestMissing && work == bestWork && it->first < beginIter->first);
        if (first || better) {
          first = false;
          bestMissing = missing;
          bestWork = work;
          beginIter = it;
        }
      }
    }
    // Hari: mode 6, the most complete waiting row may still not be allowed a reserved slot: go idle
    if (lptMode == 6 && !canAdmitRow(beginIter->second[0], (long long)beginIter->second.size())) {
      pes[pe].multiplying = false;
      peStartWaiting(pe);
      attemptFinish(-1);
      return;
    }
    auto waitingFibers = beginIter->second;
    if (!waitingFibers.size()) throw std::runtime_error("Invalid waiting fibers size");
    args = waitingFibers[0]; 
    *args.hasIncrementedConcurrentCount = true;
    conccurrentMultiplyCount++;
    for(int i = 1; i < waitingFibers.size(); ++i) readyFibers.push(waitingFibers[i]);
    fibersWaitingToStart.erase(beginIter);

    peFiberReady(PEArgs{args, pe});
    wakeAllIdlePes();
  }
}

// Start processing ready fiber
void peFiberReady(std::any any) {
  PEArgs args = std::any_cast<PEArgs>(any);
  int pe = args.pe;
  int fiber = args.fiberArgs.fiber;
  args.hasFinished = false;
  delayMultiply += simTime - args.fiberArgs.bReadyTime;

  // Hari: bookkeeping, resolve wait if PE was idle
  if (!pes[pe].multiplying) {
    peStopWaiting(pe);
    peIdle[pe] += simTime - pes[pe].waitStart;
  }

  pes[pe].waitStart = simTime;
  pes[pe].multiplying = true;
  peBusy[pe] += currsizeB[fiber];
  perPEWork[pe] += currsizeB[fiber];

  schedule(peRowDone, args, currsizeB[fiber]); // 1 multiply per cycle
}

bool isTileDone() {
  return readyFibers.empty() && fibersWaitingToStart.empty() && !aFetchCount && !bFetchCount && (currentII >= iii || TI + currentII > I);
}

// check if need to finish tile calculation
void attemptFinish(std::any any) {
  if (isTileDone()) {
    int pe = std::any_cast<int>(any);
    if (pe >= 0) {
      PE &p = pes[pe];
      p.multiplying = false;
      peStartWaiting(pe); // Hari: bookkeeping, this specific PE just went idle
    }
    bool anyMultiplying = false;
    for (int i = 0; i < PEcnt; i++) {
      // pran: only idle PEs. a PE that's still multiplying was busy since its waitStart, not idle
      if (!pes[i].multiplying) {
        peIdle[i] += simTime - pes[i].waitStart;
        pes[i].waitStart = simTime;
      }
      anyMultiplying |= pes[i].multiplying;
    }
    if (!anyMultiplying && !tileFinishing) {
      tileFinishing = true;
      // Hari: tile barrier. each PE waited from its last finished fiber (or the tile start) until now
      for (int i = 0; i < PEcnt; i++) barrierIdle += simTime - std::max(peLastFinish[i], tileStartTime);
      schedule(finishCalculate);
    }
  }
}

// C goes to DRAM, the PE doesn't wait for it and takes the next row
void peRowDone(std::any any) {
  PEArgs args = std::any_cast<PEArgs>(any);
  int pe = args.pe;
  double cDramWords = args.fiberArgs.cDramWords;
  PE &p = pes[pe];
  bool endOfTile = TI + currentII >= I;

  // Since peRowDown can be called multiple times need to make sure count is only decremented once
  if (!args.hasFinished) *args.fiberArgs.completedFiberCount -= 1;
  args.hasFinished = true;

  // all B fibers share a completed fiber Count. Once it is 0 that means all fibers for a row are completed.
  if (*args.fiberArgs.completedFiberCount <= 0) {
    if (canSendToDRAM(args.fiberArgs.row) || cDramWords == 0) {
      wakePrefetcher();
      if (cDramWords > 0) sendToDRAM(DRAMRequest{C_ROW, args.fiberArgs.row, cDramWords, endOfTile, simTime});
      if (*args.fiberArgs.hasIncrementedConcurrentCount) conccurrentMultiplyCount--;
      prefetchNow -= currsizeA[args.fiberArgs.row] * 3;
      // pran: SeaCache's adaptive prefetch size. this used to be in slidePrefetchWindowGust,
      // which nothing calls since the event-based model, so the prefetch size never changed
      if (adaptive_prefetch && elements_processed_since_last_adjustment >= adjustment_interval) {
        update_prefetch_size();
        elements_processed_since_last_adjustment = 0;
        prefetchAdjustments++;
      }
      delete(args.fiberArgs.completedFiberCount); // delete to prevent memory leak
      delete(args.fiberArgs.hasIncrementedConcurrentCount);
    }
    else {
      // channel queue is full: finish the row when it has space
      waitForDRAMSpace(args.fiberArgs.row, peRowDone, args, delayWriteback);
      return;
    }
  }

  // Hari: time this PE was done multiplying but blocked on the C writeback (0 if it wasn't blocked)
  peBlockedC[pe] += simTime - p.waitStart - currsizeB[args.fiberArgs.fiber];
  peLastFinish[pe] = simTime; // Hari: for the tile barrier stat
  p.multiplying = false;
  p.waitStart = simTime;
  // If at end of tile and no new fibers then go idle and posssibly stop calculation
  if (isTileDone()) {
    attemptFinish(pe);
  } else {
    // Try to get new row
    schedule(peTakeRow, pe);
  }
}

void printPEStats(long long totalCycles) {
  long long busy = 0, idle = 0;
  for (int pe = 0; pe < PEcnt; pe++) {
    busy += peBusy[pe];
    idle += peIdle[pe];
  }
  double peTime = (double)PEcnt * totalCycles;
  printf("PE busy = %.1f%%, idle = %.1f%%\n", 100.0 * busy / peTime, 100.0 * idle / peTime);
  // Hari: full PE time breakdown. merge still uses the old formula, so PEs have no timing during it
  long long blockedC = 0;
  for (int pe = 0; pe < PEcnt; pe++) blockedC += peBlockedC[pe];
  double busyShare = 100.0 * busy / peTime, idleShare = 100.0 * idle / peTime;
  double blockedShare = 100.0 * blockedC / peTime;
  double mergeShare = 100.0 * (totalCycles - simTime) / totalCycles;
  printf("PE time breakdown: busy = %.1f%%, idle = %.1f%%, blocked on C writeback = %.1f%%, "
         "merge (old formula, no PE timing) = %.1f%%, unaccounted = %.1f%%\n",
         busyShare, idleShare, blockedShare, mergeShare,
         100.0 - busyShare - idleShare - blockedShare - mergeShare);
  double barrierShare = 100.0 * barrierIdle / peTime;
  // Hari: no PE multiplies outside a tile, so all PE time between tiles (old-formula load/store) is idle
  double outsideShare = 100.0 * (lastTileEnd - eventCalCycle) / totalCycles;
  double limitShare = 100.0 * limitBlockedIdle / peTime;
  printf("idle split: at tile barrier = %.1f%%, between tiles (old-formula load/store) = %.1f%%, "
         "blocked by concurrent-multiply limit = %.1f%%, waiting for data inside tiles = %.1f%%\n",
         barrierShare, outsideShare, limitShare,
         idleShare - barrierShare - outsideShare - limitShare);
  printf("dispatch order = %s, max concurrent multiply = %d\n",
         lptMode == 1 ? "LPT" : lptMode == 2 ? "SPT" : lptMode == 3 ? "LPT rows only" :
         lptMode == 4 ? "LPT fibers only" : lptMode == 5 ? "fewest missing" : lptMode == 6 ? "fewest missing + reserve" : "FIFO", maxConcurrentMultiply);
  // pran: stallA/B/C add up the wait of every request, not the time PEs spent waiting,
  // so they're printed as average latency per request instead of a % of PE time
  printf("average latency: A row = %.1f cycles (%lld rows), B fiber = %.1f cycles (%lld fibers), "
         "C write = %.1f cycles (%lld rows)\n",
         stallACount ? (double)stallA / stallACount : 0.0, stallACount,
         stallBCount ? (double)stallB / stallBCount : 0.0, stallBCount,
         stallCCount ? (double)stallC / stallCCount : 0.0, stallCCount);
  printf("StallA = %lld, StallB = %lld, StallC = %lld\n", stallA, stallB, stallC);
  printf("delayPrefetch = %lld, delayBFetch = %lld, delayWriteback = %lld, delayMultiply = %lld\n",
         delayPrefetch, delayBFetch, delayWriteback, delayMultiply);
  printf("Per PE Busy:");
  for(int pe = 0; pe  < PEcnt; pe++) {
    printf(" pe%dBusy: %.1f%% ", pe, 100.0 * peBusy[pe] / totalCycles);
  }
  printf("\n");
}
