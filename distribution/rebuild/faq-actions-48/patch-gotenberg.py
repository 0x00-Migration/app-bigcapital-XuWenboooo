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

# Keep warm-up, then return Chromium's resident memory and file cache between
# exports. Gotenberg 7.10.2 already restarts a stopped worker on the next task.
supervisor_path = source / "pkg/gotenberg/supervisor.go"
supervisor = supervisor_path.read_text()
supervisor = replace_once(supervisor, '\t"sync/atomic"', '\t"sync"\n\t"sync/atomic"\n\t"time"')
supervisor = replace_once(supervisor, "\tisRestarting    atomic.Bool", """\tisRestarting    atomic.Bool
\tidleTimeout     time.Duration
\tlastActive      atomic.Int64
\tprocessMu       sync.Mutex""")
supervisor = replace_once(supervisor, "maxReqLimit int64) ProcessSupervisor {",
                          "maxReqLimit int64, idleTimeout ...time.Duration) ProcessSupervisor {")
supervisor = replace_once(supervisor, "\treturn b\n}", """\tif len(idleTimeout) > 0 && idleTimeout[0] >= time.Second {
\t\tb.idleTimeout = idleTimeout[0]
\t\tgo b.stopWhenIdle()
\t}
\treturn b
}

func (s *processSupervisor) stopWhenIdle() {
\ttick := time.NewTicker(s.idleTimeout / 2)
\tdefer tick.Stop()
\tfor range tick.C {
\t\tselect {
\t\tcase s.mutexChan <- struct{}{}:
\t\t\tif s.firstStart.Load() && s.reqQueueSize.Load() == 0 &&
\t\t\t\ttime.Since(time.Unix(0, s.lastActive.Load())) >= s.idleTimeout {
\t\t\t\tif err := s.Shutdown(); err != nil {
\t\t\t\t\ts.logger.Warn("stop idle Chromium", zap.Error(err))
\t\t\t\t} else {
\t\t\t\t\ts.reqCounter.Store(0)
\t\t\t\t\ts.logger.Info("idle Chromium stopped")
\t\t\t\t}
\t\t\t}
\t\t\t<-s.mutexChan
\t\tdefault:
\t\t}
\t}
}""")
supervisor = replace_once(supervisor, 'func (s *processSupervisor) Launch() error {\n', """func (s *processSupervisor) Launch() error {
\ts.processMu.Lock()
\tdefer s.processMu.Unlock()
""")
supervisor = replace_once(supervisor, "\ts.firstStart.Store(true)", """\ts.lastActive.Store(time.Now().UnixNano())
\ts.firstStart.Store(true)""")
supervisor = replace_once(supervisor, 'func (s *processSupervisor) Shutdown() error {\n', """func (s *processSupervisor) Shutdown() error {
\ts.processMu.Lock()
\tdefer s.processMu.Unlock()
\twasRunning := s.firstStart.Swap(false)
""")
supervisor = replace_once(supervisor, '\t\treturn fmt.Errorf("shutdown process: %w", err)',
                          '\t\ts.firstStart.Store(wasRunning)\n\t\treturn fmt.Errorf("shutdown process: %w", err)')
supervisor = replace_once(supervisor, '\t\t\t\t\tlogger.Debug("process lock released")',
                          '\t\t\t\t\ts.lastActive.Store(time.Now().UnixNano())\n\t\t\t\t\tlogger.Debug("process lock released")')
supervisor_path.write_text(supervisor)

chromium_path = source / "pkg/modules/chromium/chromium.go"
chromium = replace_once(chromium_path.read_text(), 'flags.MustInt64("chromium-restart-after"))',
                        'flags.MustInt64("chromium-restart-after"), 15*time.Second)')
chromium_path.write_text(chromium)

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
