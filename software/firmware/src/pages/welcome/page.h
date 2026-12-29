#ifndef WELCOME_PAGE_H
#define WELCOME_PAGE_H

// How long the page waits before the Trainer goes on by itself.
constexpr long WELCOME_TIMEOUT_MS = 15000;

void drawWelcomeTask(void *pvParameters);

#endif  // WELCOME_PAGE_H
