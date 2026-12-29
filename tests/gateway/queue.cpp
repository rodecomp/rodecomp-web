#include "gateway/transport.h"
#include <cassert>
#include <cstring>

using namespace controlled;
extern "C" EMSCRIPTEN_KEEPALIVE void exercise() {
  CPacketQueue input, output;
  input.Init(Capacity);
  output.Init(Capacity);
  unsigned header;
  assert(Receive(input) == 2 && !input.PeekData(4, &header));
  assert(Receive(input) == WouldBlock && input.Pending() == 2);
  EM_ASM({ Module['deliver'](); });
  assert(Receive(input) == 7);
  char packet[5];
  assert(input.PeekData(4, &header) && header >> 16 == 5);
  assert(input.GetData(header >> 16, packet) && !memcmp(packet, "\1\0\5\0A", 5));
  assert(input.GetData(4, packet) && !memcmp(packet, "\2\0\4\0", 4));
  char block[Capacity] = {};
  input.InsertData(Capacity, block);
  assert(Receive(input) == Failed && input.Pending() == Capacity);
  block[16384] = 'Z';
  output.InsertData(16385, block);
  assert(Flush(output) == 16384 && output.Pending() == 1);
  assert(Flush(output) == 1 && !output.Pending());
}
