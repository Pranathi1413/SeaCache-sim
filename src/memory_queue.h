#ifndef MEMORY_QUEUE_H
#define MEMORY_QUEUE_H

#include "memory.h"

#include <array>
#include <deque>
#include <string>
#include <vector>

extern std::string dramQueuePolicy;

class MemoryQueue {
  std::array<int, 3> rank{};
  std::array<std::deque<DRAMRequest>, 3> queues;

  std::deque<DRAMRequest> &next();

public:
  MemoryQueue(const std::string &policy);
  bool empty() const { return size() == 0; }
  int size() const;
  const DRAMRequest &front();
  void pop_front();
  void push_back(const DRAMRequest &req);
};

class MemoryQueues {
  std::vector<MemoryQueue> channels;

public:
  void init(int channelCount);
  MemoryQueue &operator[](int channel) { return channels[channel]; }
};

#endif//MEMORY_QUEUE_H
