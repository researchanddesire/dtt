#ifndef DTT_TLS_GROUP_ORDER_H
#define DTT_TLS_GROUP_ORDER_H

#include <stddef.h>

#include <initializer_list>

// Which key exchange group the Trainer asks for first when it sets up a secure
// connection (services/tlsGroups.cpp).
//
// No Arduino types here, so the native tests can include this header.
namespace tlsGroups {

// Copies `list`, which ends with `end`, into `out` with `first` moved to the
// front and every other group in the order it had. A list without `first` is
// copied as it is. Returns false when the list does not fit.
template <typename Group, size_t Size>
bool preferFirst(const Group *list, const Group first, const Group end,
                 Group (&out)[Size]) {
    size_t count = 0;
    for (const bool wanted : {true, false}) {
        for (const Group *group = list; *group != end; ++group) {
            if ((*group == first) != wanted) continue;
            if (count + 1 >= Size) return false;
            out[count++] = *group;
        }
    }
    out[count] = end;
    return true;
}

}  // namespace tlsGroups

#endif  // DTT_TLS_GROUP_ORDER_H
