#include "memory.h"
#include "memory_queue.h"
#include "headers.h"
#include "cache.h"
#include "config.h"
#include "pe.h"
#include "prefetch.h"
#include "queue.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <deque>
#include <unordered_map>
#include <unordered_set>
#include <vector>
#include <stdexcept>

int dramChannels = 4;
int maxDramChannelSize = 100; // limit max dram channel size
long long dramLatency = 100; // our guess, not from the paper

// one queue per channel
MemoryQueues dramQueue;
std::vector<bool> channelBusy;
std::vector<long long> channelBusyCycles;

// one queue per SRAM bank
std::vector<std::deque<FiberArgs>> sramBankQueue;

// fiber -> requests waiting for it, while it's on its way from DRAM
std::unordered_map<int, std::vector<FiberArgs>> waitingForFiber;

// events waiting for space in a full channel queue, one list per channel
struct SpaceWaiter {
  void (*func)(std::any);
  std::any args;
  long long blockedAt;
  long long *delay;
};
std::vector<std::deque<SpaceWaiter>> waitingForSpace;

long long hits, misses, merged;
// words and requests that went through DRAM, per type (A rows, B fibers, C rows)
double dramWords[3];
long long dramRequests[3];
int numWaitingOnDram = 0;
long long timeSpentWaitingOnDRAM = 0;
long long dramWaitStart;
std::vector<std::pair<long long, long long>> dramWaitIntervals;
std::unordered_set<int> waitingForAdmission[3];
// how many times a request had to wait for space in a full channel queue
long long spaceWaits;

void channelServe(std::any any);
void channelFree(std::any any);
void dramArrive(std::any any);

void incrementNumWaitingOnDram() {
  if (numWaitingOnDram == 0) dramWaitStart = simTime;
  ++numWaitingOnDram;
}

void decrementNumWaitingOnDram(int count = 1) {
  numWaitingOnDram -= count;
  if (numWaitingOnDram == 0 && simTime > dramWaitStart) {
    dramWaitIntervals.emplace_back(dramWaitStart, simTime);
    timeSpentWaitingOnDRAM += simTime - dramWaitStart;
  }
}

void initMemory() {
  dramQueue.init(dramChannels);
  channelBusy.assign(dramChannels, false);
  channelBusyCycles.assign(dramChannels, 0);
  waitingForSpace.assign(dramChannels, std::deque<SpaceWaiter>());
  waitingForFiber.clear();
  sramBankQueue.assign(sramBank, std::deque<FiberArgs>());
  hits = misses = merged = 0;
  for (int t = 0; t < 3; t++) {
    dramWords[t] = 0;
    dramRequests[t] = 0;
    waitingForAdmission[t].clear();
  }
  spaceWaits = 0;
  if (numWaitingOnDram > 0) decrementNumWaitingOnDram(numWaitingOnDram);
  dramWaitIntervals.clear();
  timeSpentWaitingOnDRAM = 0;
}

bool canSendToDRAM(int id) {
  int ch = id % dramChannels;
  return dramQueue[ch].size() < maxDramChannelSize;
}

// pran: [fix] the channel queue for id is full. func runs again as soon as the channel takes a request
// out of its queue, instead of retrying every 10 cycles (that added up to 10 made-up cycles each time)
void waitForDRAMSpace(RequestType type, int id, void (*func)(std::any), std::any args, long long &delay) {
  int ch = id % dramChannels;
  waitingForSpace[ch].push_back({func, args, simTime, &delay});
  if (waitingForAdmission[type].insert(id).second) incrementNumWaitingOnDram();
  spaceWaits++;
}

void sendToDRAM(std::any any) {
  DRAMRequest req = std::any_cast<DRAMRequest>(any);
  int ch = req.id % dramChannels;
  if (dramQueue[ch].size() >= maxDramChannelSize) throw std::runtime_error("DRAM channel capacity exceeded");
  dramQueue[ch].push_back(req);
  if (waitingForAdmission[req.type].erase(req.id) == 0) incrementNumWaitingOnDram();
  schedule(channelServe, ch);
}

// the channel takes the next request from its queue, if it's free
void channelServe(std::any any) {
  int ch = std::any_cast<int>(any);
  if (channelBusy[ch] || dramQueue[ch].empty()) {
    return;
  }
  DRAMRequest req = dramQueue[ch].front();
  dramQueue[ch].pop_front();
  decrementNumWaitingOnDram();

  // a spot in the queue just freed up: wake as many waiting as there are free spots.
  // they check again and wait again if someone else took the spot.
  // pran: [fix] once the queue is empty, wake all of them. a woken one may not send here after all
  // (e.g. its fiber hit in the cache), and if the queue drains nothing else would wake the rest
  int freeSpots = maxDramChannelSize - dramQueue[ch].size();
  bool wakeAll = dramQueue[ch].empty();
  while (!waitingForSpace[ch].empty() && (wakeAll || freeSpots-- > 0)) {
    SpaceWaiter waiter = waitingForSpace[ch].front();
    waitingForSpace[ch].pop_front();
    *waiter.delay += simTime - waiter.blockedAt;
    schedule(waiter.func, waiter.args);
  }

  // total DRAM bandwidth (words per cycle) is split equally between channels
  double wordsPerCycle = HBMbandwidth / dramChannels;
  long long transfer = std::max(1LL, (long long)std::ceil(req.words / wordsPerCycle));
  channelBusy[ch] = true;
  channelBusyCycles[ch] += transfer;
  dramWords[req.type] += req.words;
  dramRequests[req.type]++;

  // channel is busy for the transfer, the data arrives dramLatency after that
  schedule(channelFree, ch, transfer);
  schedule(dramArrive, req, transfer + dramLatency);
}

void channelFree(std::any any) {
  int ch = std::any_cast<int>(any);
  channelBusy[ch] = false;
  schedule(channelServe, ch);
}

void dramArrive(std::any any) {
  DRAMRequest req = std::any_cast<DRAMRequest>(any);
  if (req.type == A_ROW) {
    schedule(fiberAReady, FiberArgs{req.id, -1, 0, req.requestInitTime});
  } else if (req.type == B_FIBER) {
    for (FiberArgs waiting : waitingForFiber[req.id]) {
      schedule(fiberBReady, waiting);
    }
    waitingForFiber.erase(req.id);
  } else if (req.type == C_ROW) {
    schedule(fiberCDone, req);
  }
}

int getSramBank(FiberArgs args) {
  return args.fiber % sramBank;
}

void submitFiberMiss(std::any any) {
  FiberArgs args = std::any_cast<FiberArgs>(any);
  if (!canSendToDRAM(args.fiber)) {
    waitForDRAMSpace(B_FIBER, args.fiber, submitFiberMiss, args, delayBFetch);
    return;
  }

  misses++;
  sendToDRAM(DRAMRequest{B_FIBER, args.fiber, args.access.dramWords});
}

void finishFiberLookup(std::any any) {
  FiberArgs args = std::any_cast<FiberArgs>(any);
  auto &bankQueue = sramBankQueue[getSramBank(args)];
  bankQueue.pop_front();
  if (!bankQueue.empty()) schedule(requestFiber, bankQueue.front());

  if (args.hadPendingFill) {
    // The fill may have arrived during this access's SRAM service.
    auto pending = waitingForFiber.find(args.fiber);
    if (pending != waitingForFiber.end()) {
      pending->second.push_back(args);
    } else {
      schedule(fiberBReady, args);
    }
    merged++;
  } else if (args.access.dramWords == 0) {
    hits++;
    schedule(fiberBReady, args);
  } else {
    waitingForFiber[args.fiber] = {args};
    submitFiberMiss(args);
  }
}

void requestFiber(std::any any) {
  FiberArgs args = std::any_cast<FiberArgs>(any);
  auto &bankQueue = sramBankQueue[getSramBank(args)];
  if (!args.isInBankQueue) {
    args.isInBankQueue = true;
    bankQueue.push_back(args);
    if (bankQueue.size() > 1) return;
  }

  // Every request consumes a predicted cache use, even if a DRAM fill is pending.
  args.hadPendingFill = waitingForFiber.count(args.fiber);
  const long long hitBefore = totalhit, accessBefore = totalaccess;
  const long long dataHitBefore = data_access_hit, dataTotalBefore = data_access_total;
  args.access = accessFiberGust(args.fiber, args.row);
  if (args.hadPendingFill) {
    // A lookup of a pending fill is counted separately from hits and misses.
    totalhit = hitBefore;
    totalaccess = accessBefore;
    data_access_hit = dataHitBefore;
    data_access_total = dataTotalBefore;
  }

  schedule(finishFiberLookup, args, args.access.sramCycles);
}

void printMemoryStats(long long totalCycles) {
  printf("DRAM channel busy:");
  for (int c = 0; c < dramChannels; c++) {
    printf(" ch%d = %.1f%%", c, 100.0 * channelBusyCycles[c] / totalCycles);
  }
  printf("\n");
  printf("B fibers: %lld hits, %lld misses, %lld waited for a miss already on its way\n", hits,
         misses, merged);
  printf("DRAM words: A = %.0f (%lld rows), B = %.0f (%lld fibers), C = %.0f (%lld rows)\n",
         dramWords[A_ROW], dramRequests[A_ROW], dramWords[B_FIBER], dramRequests[B_FIBER],
         dramWords[C_ROW], dramRequests[C_ROW]);
  // pran: words / HBMbandwidth = cycles at full bandwidth, the same unit as the "DRAM access" lines above
  printf("DRAM access in event timing: A = %.0f, B = %.0f, C = %.0f\n", dramWords[A_ROW] / HBMbandwidth,
         dramWords[B_FIBER] / HBMbandwidth, dramWords[C_ROW] / HBMbandwidth);
  printf("times a request waited for space in a full DRAM queue = %lld\n", spaceWaits);
  printf("timeSpentWaitingOnDRAM = %lld cycles (%.2f%% of total)\n",
         timeSpentWaitingOnDRAM, totalCycles ? 100.0 * timeSpentWaitingOnDRAM / totalCycles : 0.0);
}
