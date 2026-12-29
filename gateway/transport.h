#pragma once

#include "Network/Connection/PacketQueue.h"
#include <algorithm>
#include <emscripten.h>

namespace controlled {
// Return byte counts or a transport result, never game packet lengths.
enum Result : int { WouldBlock = 0, Connecting = -1, Eof = -2, Failed = -3, Closed = -4 };
constexpr int Capacity = 0xA000;

EM_JS(int, stream_io, (int writing, char* data, int length), {
  const stream = Module['gameStream'];
  const view = HEAPU8.subarray(data, data + length);
  const result = writing ? stream.write(view) : stream.read(view);
  if (typeof result === 'number') return result;
  switch (result) {
    case 'would-block': return 0;
    case 'connecting': return -1;
    case 'draining': case 'eof': return -2;
    case 'closed': return -4;
    default: return -3;
  }
});

// Pump once per call; leave packet detection and consumption to ReadPacket.
inline int Receive(CPacketQueue& input) {
  char chunk[2048];
  const int room = Capacity - input.Pending();
  if (room <= 0) return Failed; // Parser must consume complete packets before polling again.
  const int received = stream_io(0, chunk, std::min(room, 2048));
  if (received > 0) input.InsertData(received, chunk);
  return received;
}

inline int Flush(CPacketQueue& output) {
  if (output.Pending() > Capacity) return Failed;
  if (!output.Pending()) return WouldBlock;
  const int sent = stream_io(1, output.Data(), output.Pending());
  if (sent > 0) output.RemoveData(sent);
  return sent;
}
} // namespace controlled
