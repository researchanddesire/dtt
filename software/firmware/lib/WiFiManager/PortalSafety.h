#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>

namespace portal_safety {
    // Each setup session serves its save form with a fresh random token.
    constexpr std::size_t SAVE_TOKEN_BYTES = 16;
    constexpr std::size_t SAVE_TOKEN_LENGTH = SAVE_TOKEN_BYTES * 2;

    inline void formatToken(const uint8_t (&bytes)[SAVE_TOKEN_BYTES],
                            char (&token)[SAVE_TOKEN_LENGTH + 1]) {
        static constexpr char DIGITS[] = "0123456789abcdef";
        for (std::size_t index = 0; index < SAVE_TOKEN_BYTES; ++index) {
            token[2 * index] = DIGITS[bytes[index] >> 4];
            token[2 * index + 1] = DIGITS[bytes[index] & 0xf];
        }
        token[SAVE_TOKEN_LENGTH] = '\0';
    }

    // Accepts only the current session's token. No session, no match. The
    // comparison time does not depend on where the values differ.
    inline bool tokenMatches(const char (&expected)[SAVE_TOKEN_LENGTH + 1],
                             const char *submitted, std::size_t length) {
        if (expected[0] == '\0' || submitted == nullptr ||
            length != SAVE_TOKEN_LENGTH)
            return false;
        uint8_t difference = 0;
        for (std::size_t index = 0; index < SAVE_TOKEN_LENGTH; ++index)
            difference |= static_cast<uint8_t>(expected[index] ^ submitted[index]);
        return difference == 0;
    }

    // Unsigned elapsed time remains correct when the millisecond clock wraps.
    inline uint32_t remaining(uint32_t start, uint32_t duration, uint32_t now) {
        const uint32_t elapsed = now - start;
        return elapsed >= duration ? 0 : duration - elapsed;
    }

    template <typename Server, typename Address>
    std::unique_ptr<Server> makeServer(bool captive, const Address &apAddress,
                                       uint16_t port) {
        if (captive)
            return std::unique_ptr<Server>(new Server(apAddress, port));
        return std::unique_ptr<Server>(new Server(port));
    }
}  // namespace portal_safety
