#include "TrustedAuthorities.h"

#if defined(ARDUINO_ARCH_ESP32)

namespace firmware {

const std::uint8_t TRUSTED_AUTHORITIES[] = {
#include <TrustedAuthorityList.inc>
};

}  // namespace firmware

#endif  // defined(ARDUINO_ARCH_ESP32)
