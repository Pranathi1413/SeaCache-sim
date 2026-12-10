#ifndef PREFETCH_H
#define PREFETCH_H

#include <any>
#include <queue>
#include <unordered_map>
#include <vector>
#include "pe.h"

extern int currentII;
extern long long aFetchCount, bFetchCount;
extern int conccurrentMultiplyCount, maxConcurrentMultiply;
bool canAdmitRow(const FiberArgs &a, long long arrived);
// Hari: fibers ready to multiply, waiting for a free PE.
// LPT off (default): first in, first out, the same order as the old std::queue.
// LPT on (SEACACHE_LPT=1): longest fiber first (Longest Processing Time), ties in arrival order.
// SPT (SEACACHE_LPT=2): shortest fiber first, the opposite order, used as a control.
extern int lptMode; // 0 = FIFO (default), 1 = LPT, 2 = SPT
class ReadyFiberQueue {
public:
  void push(const FiberArgs &args);
  bool empty() const { return heap.empty(); }
  const FiberArgs &front() const { return heap.top().args; }
  void pop() { heap.pop(); }
private:
  struct Entry { long long key; long long seq; FiberArgs args; };
  struct Order {
    bool operator()(const Entry &a, const Entry &b) const {
      if (a.key != b.key) return a.key < b.key; // bigger key comes out first
      return a.seq > b.seq;                     // same key: earlier arrival first
    }
  };
  std::priority_queue<Entry, std::vector<Entry>, Order> heap;
  long long nextSeq = 0;
};
extern ReadyFiberQueue readyFibers;
extern std::unordered_map<int, std::vector<FiberArgs>> fibersWaitingToStart;

void initPrefetch();
void wakePrefetcher(long long delay = 0);

// events
void prefetchA(std::any any);
void fiberAReady(std::any any);
void fiberBReady(std::any any);
void fiberCDone(std::any any);

#endif//PREFETCH_H
