#ifndef SEGMENT_LIST_H
#define SEGMENT_LIST_H

// The session's segment list holds the page being trained and no more.
// clear() keeps a vector's storage and push_back grows it by doubling, so a
// Trainer that had once loaded a 100-segment page kept room for 128 segments
// for every later page, a 3-segment one included, and while the list grew it
// held the old storage and the doubled one at once. The old storage is given
// back before the page is read, and the new one is taken once, at its size.
// A plain template so the host tests can check it.

#include <cstddef>

template <typename List>
inline void resetSegmentList(List &segments, std::size_t count) {
    List().swap(segments);  // frees the old segments and their storage
    segments.reserve(count);
}

#endif  // SEGMENT_LIST_H
