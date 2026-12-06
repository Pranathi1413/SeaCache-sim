#include "memory_queue.h"

#include <stdexcept>

std::string dramQueuePolicy = "fifo";

struct QueuePolicy {
  const char *name;
  std::array<int, 3> ranks;
};

const QueuePolicy allowedPolicies[] = {
  {"fifo", {0, 0, 0}},
  {"ABC", {0, 1, 2}},
  {"ACB", {0, 2, 1}},
  {"BAC", {1, 0, 2}},
  {"BCA", {2, 0, 1}},
  {"CAB", {1, 2, 0}},
  {"CBA", {2, 1, 0}},
  {"a_first", {0, 1, 1}},
  {"b_first", {1, 0, 1}},
  {"c_first", {1, 1, 0}},
};

MemoryQueue::MemoryQueue(const std::string &policy) {
  for (const QueuePolicy &allowed : allowedPolicies) {
    if (policy == allowed.name) {
      rank = allowed.ranks;
      return;
    }
  }
  throw std::invalid_argument("Unknown DRAM queue policy: " + policy);
}

std::deque<DRAMRequest> &MemoryQueue::next() {
  for (auto &queue : queues) {
    if (!queue.empty()) return queue;
  }
  throw std::out_of_range("DRAM queue is empty");
}

int MemoryQueue::size() const {
  return static_cast<int>(queues[0].size() + queues[1].size() + queues[2].size());
}

const DRAMRequest &MemoryQueue::front() {
  return next().front();
}

void MemoryQueue::pop_front() {
  next().pop_front();
}

void MemoryQueue::push_back(const DRAMRequest &req) {
  queues[rank[req.type]].push_back(req);
}

void MemoryQueues::init(int channelCount) {
  channels.assign(channelCount, MemoryQueue(dramQueuePolicy));
}
