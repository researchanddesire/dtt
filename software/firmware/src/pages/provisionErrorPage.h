#ifndef DTT_PROVISION_ERROR_PAGE_H
#define DTT_PROVISION_ERROR_PAGE_H

// The header of the provisioning error page (drawProvisionError), chosen by
// the error the page shows. A trainer that was asked to re-link can fail in
// another way on its next Retry, and that error is not a linking problem.
//
// No Arduino types here, so the native tests can include this header.
#include "../constants/strings.h"

namespace provisionErrorPage {

template <typename Text>
const char* header(const Text& error) {
    return error == PAGE_RELINK_CONTENT ? PAGE_RELINK_HEADER
                                        : PAGE_PROVISION_FAILED_HEADER;
}

}  // namespace provisionErrorPage

#endif  // DTT_PROVISION_ERROR_PAGE_H
