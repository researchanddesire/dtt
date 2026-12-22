#ifndef DASHBOARD_STATE_H
#define DASHBOARD_STATE_H

struct DashboardState {
    bool isPaired = true;
    bool hasUpdate = false;
    bool preflightPending = true;
    // The dashboard holds this trainer bound to a device key it does not hold;
    // its owner must press Re-link (services/deviceKey.h).
    bool needsRelink = false;
};

#endif  // DASHBOARD_STATE_H
