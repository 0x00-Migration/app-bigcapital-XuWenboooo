#!/usr/bin/env python3
"""Adapt the pinned Gotenberg command to a private application process."""

from pathlib import Path
import sys


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Unexpected pinned source around {old!r}")
    return source.replace(old, new, 1)


source, mode = Path(sys.argv[1]), sys.argv[2]
api_path = source / "pkg/modules/api/api.go"
api = replace_once(api_path.read_text(), '\t"net/http"', '\t"net"\n\t"net/http"')
api = replace_once(api, 'if a.port < 1 || a.port > 65535 {', 'if a.port < 0 || a.port > 65535 {')
anchor = "\t// As the following code is blocking, run it in a goroutine."
api = replace_once(
    api,
    anchor,
    """\t// Bind before publishing the endpoint so port zero needs no probe-and-bind race.
\tlistener, err := net.Listen("tcp4", fmt.Sprintf("127.0.0.1:%d", a.port))
\tif err != nil {
\t\treturn fmt.Errorf("bind local PDF API: %w", err)
\t}
\ta.srv.Listener = listener
\ta.port = listener.Addr().(*net.TCPAddr).Port
\tfmt.Printf("BIGCAPITAL_GOTENBERG_URL=http://%s\\n", listener.Addr())

""" + anchor,
)
api = replace_once(api, 'fmt.Sprintf(":%d", a.port), server', 'listener.Addr().String(), server')
api_path.write_text(api)

main_path = source / "cmd/gotenberg/main.go"
modules = ["api", "chromium", "logging", "pdfcpu", "pdfengines", "prometheus", "webhook"]
if mode == "full":
    modules += ["libreoffice", "libreoffice/api", "qpdf"]
imports = "\n".join(f'\t_ "github.com/gotenberg/gotenberg/v7/pkg/modules/{module}"' for module in sorted(modules))
main = replace_once(
    main_path.read_text(), '\t_ "github.com/gotenberg/gotenberg/v7/pkg/standard"', imports,
)
main_path.write_text(main)

if mode == "full":
    office_path = source / "pkg/modules/libreoffice/api/libreoffice.go"
    office = office_path.read_text()
    first_launch = "\tcmd, err := gotenberg.CommandContext(ctx, logger, p.arguments.binPath, args...)"
    second_launch = "\tcmd = gotenberg.Command(logger, p.arguments.binPath, args...)"
    assert office.count(first_launch) == office.count(second_launch) == 1
    start = office.index(first_launch)
    end = office.index(second_launch) + len(second_launch)
    office = office[:start] + (
        "\t// LibreOffice 24.2 starts as a listener immediately on a fresh profile.\n"
        "\tcmd := gotenberg.Command(logger, p.arguments.binPath, args...)"
    ) + office[end:]
    office_path.write_text(office)
