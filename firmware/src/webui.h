// Small web page and JSON API for choosing effects, brightness and power.
//   GET /            control page
//   GET /api/state   current settings, effect list and stats as JSON
//   GET /api/set?effect=3&brightness=120&power=1&cycle=0&cycleSeconds=90
//                    change any of those (all optional); returns the state
//   GET /api/next    skip to the next effect in the playlist
#pragma once

void webBegin();
void webPoll();
