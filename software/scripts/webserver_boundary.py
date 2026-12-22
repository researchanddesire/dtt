"""Bound the multipart boundary in the Arduino 2 WebServer that runs the setup portal.

arduino-esp32 3.3.8 refuses multipart boundaries longer than the RFC 2046
limit of 70 characters (GHSA-8cmm-3887-r32j / CVE-2026-42854). The pinned
2.0.17 core lacks that check, so every build compiles a copy of
libraries/WebServer/src/Parsing.cpp that refuses a boundary that is empty or
longer than 70 characters before the request is parsed further.
"""
from pathlib import Path
import re

CHECK_FUNCTION = "webserver_multipart_boundary_valid"
PARSE_REQUEST_SYMBOL = "_ZN9WebServer13_parseRequestER10WiFiClient"

_PARSE_REQUEST = "bool WebServer::_parseRequest(WiFiClient& client) {"
_BOUNDARY = """          boundaryStr = headerValue.substring(headerValue.indexOf('=') + 1);
          boundaryStr.replace("\\"","");
          isForm = true;"""
# Reviewed with the change: the only boundary consumer and its buffer.
_UNCHANGED = (
    "if (!_parseForm(client, boundaryStr, _clientContentLength)) {",
    "char fastBoundary[ fastBoundaryLen ];",
)

CHECK_DEFINITION = """// Multipart boundaries must be 1 to 70 characters (RFC 2046), the limit that
// arduino-esp32 3.3.8 enforces for GHSA-8cmm-3887-r32j / CVE-2026-42854.
extern "C" __attribute__((noinline)) bool %s(size_t length)
{
  return length >= 1 && length <= 70;
}

""" % CHECK_FUNCTION

_CHECKED_BOUNDARY = _BOUNDARY.replace("          isForm = true;", """\
          if (!%s(boundaryStr.length())) {
            log_e("Multipart boundary length %%u is outside 1-70", boundaryStr.length());
            return false;
          }
          isForm = true;""" % CHECK_FUNCTION)


def bound_multipart_boundary(source):
    """Return the pinned Parsing.cpp with the boundary length check added."""
    for pinned in (_PARSE_REQUEST, _BOUNDARY) + _UNCHANGED:
        if source.count(pinned) != 1:
            raise ValueError("Pinned Arduino WebServer multipart parser changed; review required")
    source = source.replace(_PARSE_REQUEST, CHECK_DEFINITION + _PARSE_REQUEST)
    return source.replace(_BOUNDARY, _CHECKED_BOUNDARY)


_SECTION = re.compile(r"^[ \t]+(\.text\.\S+)(.*)$")
_ENTRY = re.compile(r"\s*(0x[0-9a-fA-F]+)\s+(0x[0-9a-fA-F]+)\s+\S.*")


def _retained_sections(content):
    marker = "Linker script and memory map"
    if content.count(marker) != 1:
        raise ValueError("Link map has no unique retained-section boundary")
    lines = content.split(marker, 1)[1].splitlines()
    retained = set()
    for index, line in enumerate(lines):
        section = _SECTION.match(line)
        if section is None:
            continue
        name, entry = section.groups()
        if not entry.strip() and index + 1 < len(lines):
            entry = lines[index + 1]
        fields = _ENTRY.fullmatch(entry)
        if fields and int(fields.group(1), 16) and int(fields.group(2), 16):
            retained.add(name)
    return retained


def verify_link_map(path):
    """Fail if the firmware links the WebServer parser without the check."""
    try:
        content = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise ValueError("WebServer link map is missing or unreadable") from error
    retained = _retained_sections(content)
    if (any(name.startswith(".text._ZN9WebServer13_parseRequest") for name in retained)
            and ".text." + CHECK_FUNCTION not in retained):
        raise ValueError("WebServer is linked without the multipart boundary check")


def install(env):
    def configure_node(build_env, node):
        original = Path(node.srcnode().get_abspath())
        source = bound_multipart_boundary(original.read_text(encoding="utf-8"))
        destination = Path(build_env.subst("$BUILD_DIR")) / "configured-webserver" / "Parsing.cpp"
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists() or destination.read_text(encoding="utf-8") != source:
            destination.write_text(source, encoding="utf-8", newline="\n")
        if "espidf" in env.get("PIOFRAMEWORK", []):
            # The ESP-IDF build of the Arduino component compiles its own
            # WebServer archive, searched after the project libraries. Request
            # the parser up front so the link takes this copy.
            env.AppendUnique(LINKFLAGS=["-Wl,-u," + PARSE_REQUEST_SYMBOL])
        return build_env.Object(str(destination),
                                CPPPATH=list(build_env.get("CPPPATH", [])) + [str(original.parent)])[0]

    env.AddBuildMiddleware(configure_node, "*/WebServer/src/Parsing.cpp")
