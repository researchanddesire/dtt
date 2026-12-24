#pragma once

#include <cstdint>

namespace firmware {

// The certificate authorities the Trainer accepts when it opens a secure
// connection, for WiFiClientSecure::setCACertBundle(). They come from
// certs/trusted-authorities.pem, which says how to change them; the build packs
// them (../scripts/trusted_authorities.py). A server with a certificate of any
// other authority is out of reach, for updates too.
extern const std::uint8_t TRUSTED_AUTHORITIES[];

}  // namespace firmware
