#ifndef WM_STRINGS_H
#define WM_STRINGS_H

#include "wm_consts.h"  // include constants, tokens, routes

constexpr char HTTP_HEAD_START[] PROGMEM =
    "<!DOCTYPE html>"
    "<html lang='en'><head>"
    "<meta name='format-detection' content='telephone=no'>"
    "<meta charset='UTF-8'>"
    "<meta  name='viewport' "
    "content='width=device-width,initial-scale=1,user-scalable=no'/>"
    "<title>{v}</title>";

constexpr char HTTP_SCRIPT[] PROGMEM =
    "<script>function c(l){"
    "document.getElementById('s').value=l.getAttribute('data-ssid')||l."
    "innerText||l.textContent;"
    "p = l.nextElementSibling.classList.contains('l');"
    "document.getElementById('p').disabled = !p;"
    "if(p)document.getElementById('p').focus();};"
    "function f() {var x = "
    "document.getElementById('p');x.type==='password'?x.type='text':x.type='"
    "password';}"
    "</script>";  // @todo add button states, disable on click , show ack ,
                  // spinner etc

constexpr char HTTP_HEAD_END[] PROGMEM =
    "</head><body class='{c}'><div class='wrap'>";  // {c} = _bodyclass
constexpr char HTTP_ROOT_MAIN[] PROGMEM = "<h1>{t}</h1><h3>{v}</h3>";

const char* const HTTP_PORTAL_MENU[] PROGMEM = {
    "<form action='/wifi'    method='get'><button>Configure "
    "WiFi</button></form><br/>\n",
};

constexpr char HTTP_ITEM_QI[] PROGMEM =
    "<div role='img' aria-label='{r}%' title='{r}%' class='q q-{q} {i} "
    "{h}'></div>";  // rssi icons
const char HTTP_ITEM_QP[] PROGMEM =
    "<div class='q {h}'>{r}%</div>";  // rssi percentage {h} = hidden showperc
                                      // pref
const char HTTP_ITEM[] PROGMEM =
    "<div><a href='#p' onclick='c(this)' "
    "data-ssid='{V}'>{v}</a>{qi}{qp}</div>";  // {q} = HTTP_ITEM_QI, {r} =

const char HTTP_FORM_START[] PROGMEM = "<form method='POST' action='{v}'>";
const char HTTP_FORM_TOKEN[] PROGMEM =
    "<input type='hidden' name='token' value='{v}'>";
const char HTTP_FORM_WIFI[] PROGMEM =
    "<label for='s'>SSID</label><input id='s' name='s' maxlength='32' "
    "autocorrect='off' autocapitalize='none' placeholder='{v}'><br/><label "
    "for='p'>Password</label><input id='p' name='p' maxlength='64' "
    "type='password' placeholder='{p}'><input type='checkbox' id='showpass' "
    "onclick='f()'> <label for='showpass'>Show Password</label><br/>";
const char HTTP_FORM_WIFI_END[] PROGMEM = "";
const char HTTP_FORM_STATIC_HEAD[] PROGMEM = "<hr><br/>";
const char HTTP_FORM_END[] PROGMEM =
    "<br/><br/><button type='submit'>Save</button></form>";
const char HTTP_FORM_LABEL[] PROGMEM = "<label for='{i}'>{t}</label>";
const char HTTP_SCAN_LINK[] PROGMEM =
    "<br/><form action='/wifi?refresh=1' method='POST'><button name='refresh' "
    "value='1'>Refresh</button></form>";
// The answer to Save. While the Trainer tries the network ({n}), the page
// asks every three seconds how it went; then it says why it did not work, in
// the words of the Trainer's own screen.
const char HTTP_JOINING[] PROGMEM =
    "<meta http-equiv='refresh' content='3;url=/wifijoin'>"
    "<div class='msg P'><strong>Connecting</strong><br/>The Trainer is "
    "joining <b>{n}</b>. This can take half a minute. Trainer Setup closes "
    "once it is connected.</div>";
const char HTTP_NOT_JOINED[] PROGMEM =
    "<div class='msg D'><strong>{t}</strong><br/>{v}</div>";
const char HTTP_JOIN_AGAIN[] PROGMEM =
    "<form action='/wifi' method='get'><button>Choose the network "
    "again</button></form>";
const char HTTP_END[] PROGMEM = "</div></body></html>";

const char HTTP_STATUS_ON[] PROGMEM =
    "<div class='msg S'><strong>Connected</strong> to {v}<br/><em><small>with "
    "IP {i}</small></em></div>";
const char HTTP_STATUS_OFF[] PROGMEM =
    "<div class='msg {c}'><strong>Not connected</strong> to "
    "{v}{r}</div>";  // {c=class} {v=ssid} {r=status_off}
const char HTTP_STATUS_OFFPW[] PROGMEM =
    "<br/>Authentication failure";  // STATION_WRONG_PASSWORD,  no eps32
const char HTTP_STATUS_OFFNOAP[] PROGMEM =
    "<br/>AP not found";  // WL_NO_SSID_AVAIL
const char HTTP_STATUS_OFFFAIL[] PROGMEM =
    "<br/>Could not connect";  // WL_CONNECT_FAILED
const char HTTP_STATUS_NONE[] PROGMEM = "<div class='msg'>No AP set</div>";
const char HTTP_BR[] PROGMEM = "<br/>";

const char HTTP_STYLE[] PROGMEM =
    "<style>"
    ".c,body{text-align:center;font-family:verdana}div,input,select{padding:"
    "5px;font-size:1em;margin:5px 0;box-sizing:border-box}"
    "input,button,select,.msg{border-radius:.3rem;width: "
    "100%}input[type=radio],input[type=checkbox]{width:auto}"
    "button,input[type='button'],input[type='submit']{cursor:pointer;border:0;"
    "background-color:#1fa3ec;color:#fff;line-height:2.4rem;font-size:1.2rem;"
    "width:100%}"
    "input[type='file']{border:1px solid #1fa3ec}"
    ".wrap "
    "{text-align:left;display:inline-block;min-width:260px;max-width:500px}"
    // links
    "a{color:#000;font-weight:700;text-decoration:none}a:hover{color:#1fa3ec;"
    "text-decoration:underline}"
    // // quality icons
    // ".q{height:16px;margin:0;padding:0 "
    // "5px;text-align:right;min-width:38px;float:right}.q.q-0:after{background-"
    // "position-x:0}.q.q-1:after{background-position-x:-16px}.q.q-2:after{"
    // "background-position-x:-32px}.q.q-3:after{background-position-x:-48px}.q.q-"
    // "4:after{background-position-x:-64px}.q.l:before{background-position-x:-"
    // "80px;padding-right:5px}.ql "
    // ".q{float:left}.q:after,.q:before{content:'';width:16px;height:16px;"
    // "display:inline-block;background-repeat:no-repeat;background-position: "
    // "16px 0;"
    // "background-image:url('data:image/"
    // "png;base64,iVBORw0KGgoAAAANSUhEUgAAAGAAAAAQCAMAAADeZIrLAAAAJFBMVEX///"
    // "8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADHJj5lAAAAC3RSTlMAIjN3iJmqu8zd"
    // "7vF8pzcAAABsSURBVHja7Y1BCsAwCASNSVo3/v+/"
    // "BUEiXnIoXkoX5jAQMxTHzK9cVSnvDxwD8bFx8PhZ9q8FmghXBhqA1faxk92PsxvRc2CCCFdhQC"
    // "bRkLoAQ3q/wWUBqG35ZxtVzW4Ed6LngPyBU2CobdIDQ5oPWI5nCUwAAAAASUVORK5CYII=');}"
    // // icons @2x media query (32px rescaled)
    // "@media (-webkit-min-device-pixel-ratio: 2),(min-resolution: "
    // "192dpi){.q:before,.q:after {"
    // "background-image:url('data:image/"
    // "png;base64,iVBORw0KGgoAAAANSUhEUgAAALwAAAAgCAMAAACfM+KhAAAALVBMVEX///"
    // "8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADAOrOgAAAADnRSTlMA"
    // "ESIzRGZ3iJmqu8zd7gKjCLQAAACmSURBVHgB7dDBCoMwEEXRmKlVY3L//"
    // "3NLhyzqIqSUggy8uxnhCR5Mo8xLt+14aZ7wwgsvvPA/ofv9+44334UXXngvb6XsFhO/"
    // "VoC2RsSv9J7x8BnYLW+AjT56ud/uePMdb7IP8Bsc/"
    // "e7h8Cfk912ghsNXWPpDC4hvN+D1560A1QPORyh84VKLjjdvfPFm++i9EWq0348XXnjhhT+"
    // "4dIbCW+WjZim9AKk4UZMnnCEuAAAAAElFTkSuQmCC');"
    // "background-size: 95px 16px;}}"
    // msg callouts
    ".msg{padding:20px;margin:20px 0;border:1px solid "
    "#eee;border-left-width:5px;border-left-color:#777}.msg "
    "h4{margin-top:0;margin-bottom:5px}.msg.P{border-left-color:#1fa3ec}.msg.P "
    "h4{color:#1fa3ec}.msg.D{border-left-color:#dc3630}.msg.D "
    "h4{color:#dc3630}.msg.S{border-left-color: #5cb85c}.msg.S h4{color: "
    "#5cb85c}"
    // lists
    "dt{font-weight:bold}dd{margin:0;padding:0 0 0.5em 0;min-height:12px}"
    "td{vertical-align: top;}"
    ".h{display:none}"
    "button{transition: 0s opacity;transition-delay: 3s;transition-duration: "
    "0s;cursor: pointer}"
    "button.D{background-color:#dc3630}"
    "button:active{opacity:50% !important;cursor:wait;transition-delay: 0s}"
    // invert
    "body.invert{background-color:#060606;}"
    "body.invert,body.invert a,body.invert h1 {color:#fff;}"
    "body.invert .msg{color:#fff;background-color:#282828;border-top:1px solid "
    "#555;border-right:1px solid #555;border-bottom:1px solid #555;}"
    "body.invert .q[role=img]{-webkit-filter:invert(1);filter:invert(1);}"
    ":disabled {opacity: 0.5;}"
    "</style>";

const char S_brand[] PROGMEM = "R+D Labs";
const char S_GET[] PROGMEM = "GET";
const char S_POST[] PROGMEM = "POST";
const char S_NA[] PROGMEM = "Unknown";
const char S_passph[] PROGMEM = "********";
const char S_titlewifi[] PROGMEM = "Config DTT";
const char S_nonetworks[] PROGMEM = "No networks found. Refresh to scan again.";
const char S_nonetwork[] PROGMEM = "No network";
const char S_nonetworkhelp[] PROGMEM = "Pick one, or type its name.";
const char S_wrongpassword[] PROGMEM = "Wrong password";
const char S_wrongpasswordhelp[] PROGMEM =
    "Check the password and save it again.";
const char S_notfoundnetwork[] PROGMEM = "Network not found";
const char S_notfoundnetworkhelp[] PROGMEM =
    "Move the Trainer closer to the router, or pick another network. The "
    "Trainer needs 2.4 GHz Wi-Fi.";
const char S_notjoined[] PROGMEM = "Can't connect";
const char S_notjoinedhelp[] PROGMEM =
    "Check the password, or move the Trainer closer to the router. The "
    "Trainer needs WPA2 or WPA3.";
const char S_staticip[] PROGMEM = "Static IP";
const char S_staticgw[] PROGMEM = "Static gateway";
const char S_staticdns[] PROGMEM = "Static DNS";
const char S_subnet[] PROGMEM = "Subnet";
const char S_notfound[] PROGMEM = "File not found\n\n";
const char S_uri[] PROGMEM = "URI: ";
const char S_method[] PROGMEM = "\nMethod: ";
const char S_args[] PROGMEM = "\nArguments: ";

// softap ssid default prefix
const char S_ssidpre[] PROGMEM = "RD";

#endif
