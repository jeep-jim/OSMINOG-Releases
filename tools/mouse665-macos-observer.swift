// Passive, bounded observation of an owned GitHub macOS runner.
// Never activate a window, post input, or request/change a permission.
import AppKit
import CoreGraphics
import Foundation
import Darwin

enum ObservationError: Error { case invalid(String) }
func require(_ value: Bool, _ message: String) throws {
    if !value { throw ObservationError.invalid(message) }
}
let environment = ProcessInfo.processInfo.environment
let arguments = Array(CommandLine.arguments.dropFirst())
try require(arguments.count == 4 && arguments[0] == "--output" && arguments[2] == "--max-seconds", "Expected output and time bound")
let output = URL(fileURLWithPath: arguments[1], isDirectory: true).standardizedFileURL
let maximum = Double(arguments[3]) ?? 0
let temporary = URL(fileURLWithPath: environment["RUNNER_TEMP"] ?? "/invalid", isDirectory: true).standardizedFileURL
try require(environment["CI"] == "true" && environment["GITHUB_ACTIONS"] == "true"
    && environment["RUNNER_OS"] == "macOS" && environment["GITHUB_REPOSITORY"] == "jeep-jim/OSMINOG-Releases"
    && environment["GITHUB_REF"] == "refs/heads/mouse/publish65-macos-session", "Owned publisher macOS CI only")
try require(maximum > 0 && maximum <= 7200 && output.lastPathComponent == "macos-observation"
    && output.path.hasPrefix(temporary.path + "/") && FileManager.default.fileExists(atPath: output.path), "Invalid observation boundary")

final class Observer {
    let output: URL
    let maximum: Double
    let began = ProcessInfo.processInfo.systemUptime
    let started = Date()
    var snapshots: [[String: Any]] = []
    var events: [[String: Any]] = []
    var frames: [Int: [String: Any]] = [:]
    var failures: [[String: Any]] = []
    var eventTap: CFMachPort?
    var eventSource: CFRunLoopSource?
    var tapAllowed = false
    var tapStatus = "not-started"
    var captureAllowed = false
    var screenshot: Process?
    var shotStarted = 0.0
    var shotSlot = 0
    var shotNumber = 0
    var shotPath: URL?
    var shotKillSent = false
    var nextShot = 0.0
    var lastFlush = 0.0
    var finished = false
    var nativeSupervisorPID: Any = NSNull()
    let formatter = ISO8601DateFormatter()

    init(output: URL, maximum: Double) {
        self.output = output; self.maximum = maximum
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
    }
    func stamp() -> [String: Any] {
        ["at": formatter.string(from: Date()), "epochMs": Date().timeIntervalSince1970 * 1000,
         "elapsedMs": (ProcessInfo.processInfo.systemUptime - began) * 1000]
    }
    func write(_ filename: String, _ value: Any) throws {
        let bytes = try JSONSerialization.data(withJSONObject: value, options: [.sortedKeys])
        try bytes.write(to: output.appendingPathComponent(filename), options: .atomic)
    }
    func failure(_ phase: String, _ detail: String) {
        failures.append(stamp().merging(["phase": phase, "detail": String(detail.prefix(600))]) { _, value in value })
        if failures.count > 64 { failures.removeFirst(failures.count - 64) }
    }
    func mouse(_ type: CGEventType, _ event: CGEvent) {
        if type == .tapDisabledByTimeout || type == .tapDisabledByUserInput {
            tapStatus = "disabled-" + String(type.rawValue)
            // A disabled diagnostic tap is deliberately never reenabled.
            failure("eventTap", tapStatus)
            return
        }
        let point = event.location
        var row = stamp()
        row["type"] = type.rawValue; row["x"] = point.x; row["y"] = point.y
        row["eventTimestamp"] = event.timestamp
        row["sourcePID"] = event.getIntegerValueField(.eventSourceUnixProcessID)
        row["targetPID"] = event.getIntegerValueField(.eventTargetUnixProcessID)
        row["button"] = event.getIntegerValueField(.mouseEventButtonNumber)
        row["clickCount"] = event.getIntegerValueField(.mouseEventClickState)
        events.append(row)
        if events.count > 4096 { events.removeFirst(events.count - 4096) }
    }
    func start() throws {
        try FileManager.default.createDirectory(at: output.appendingPathComponent("frames"), withIntermediateDirectories: false)
        tapAllowed = CGPreflightListenEventAccess()
        captureAllowed = CGPreflightScreenCaptureAccess()
        tapStatus = tapAllowed ? "creation-failed" : "permission-not-already-available"
        if tapAllowed {
            let types: [CGEventType] = [.leftMouseDown, .leftMouseUp, .rightMouseDown, .rightMouseUp,
                                       .mouseMoved, .leftMouseDragged, .rightMouseDragged, .scrollWheel]
            let mask = types.reduce(CGEventMask(0)) { $0 | (CGEventMask(1) << $1.rawValue) }
            eventTap = CGEvent.tapCreate(tap: .cgSessionEventTap, place: .headInsertEventTap,
                options: .listenOnly, eventsOfInterest: mask, callback: { _, type, event, context in
                    if let context = context {
                        Unmanaged<Observer>.fromOpaque(context).takeUnretainedValue().mouse(type, event)
                    }
                    return Unmanaged.passUnretained(event)
                }, userInfo: Unmanaged.passUnretained(self).toOpaque())
            if let tap = eventTap, let source = CFMachPortCreateRunLoopSource(kCFAllocatorDefault, tap, 0) {
                eventSource = source
                CFRunLoopAddSource(CFRunLoopGetCurrent(), source, .commonModes)
                tapStatus = "listen-only"
            } else { failure("eventTap", "Already permitted listen-only tap could not be created") }
        }
        try write("ready.json", ["schema": 1, "observerStarted": true, "pid": ProcessInfo.processInfo.processIdentifier,
            "maxSeconds": maximum, "startedAt": formatter.string(from: started),
            "captureAlreadyAllowed": captureAllowed, "listenAlreadyAllowed": tapAllowed,
            "eventTap": tapStatus, "inputPosted": false, "permissionRequested": false])
        tick()
    }
    func snapshot() {
        var row = stamp()
        row["nativeSupervisorPID"] = nativeSupervisorPID
        if let app = NSWorkspace.shared.frontmostApplication {
            row["frontmost"] = ["pid": app.processIdentifier, "bundleID": app.bundleIdentifier ?? "",
                "name": app.localizedName ?? "", "bundlePath": app.bundleURL?.path ?? "", "active": app.isActive]
        } else { row["frontmost"] = NSNull() }
        let all = CGWindowListCopyWindowInfo([.optionOnScreenOnly, .excludeDesktopElements], kCGNullWindowID) as? [[String: Any]]
        row["windowListAvailable"] = all != nil
        row["windowCount"] = all?.count ?? 0
        row["windowsTruncated"] = (all?.count ?? 0) > 64
        row["windows"] = Array((all ?? []).prefix(64)).map { value -> [String: Any] in
            ["number": value[kCGWindowNumber as String] ?? NSNull(),
             "ownerPID": value[kCGWindowOwnerPID as String] ?? NSNull(),
             "owner": value[kCGWindowOwnerName as String] ?? "",
             "name": String((value[kCGWindowName as String] as? String ?? "").prefix(240)),
             "bounds": value[kCGWindowBounds as String] ?? [:],
             "layer": value[kCGWindowLayer as String] ?? NSNull(),
             "alpha": value[kCGWindowAlpha as String] ?? NSNull(),
             "onScreen": value[kCGWindowIsOnscreen as String] ?? false]
        }
        snapshots.append(row)
        if snapshots.count > 128 { snapshots.removeFirst(snapshots.count - 128) }
        let cutoff = (ProcessInfo.processInfo.systemUptime - began) * 1000 - 60000
        events.removeAll { ($0["elapsedMs"] as? Double ?? 0) < cutoff }
    }
    func pollScreenshot(_ now: Double) {
        guard let child = screenshot else { return }
        if child.isRunning {
            if now - shotStarted > 2 && !shotKillSent {
                failure("screencapture", "Owned screenshot child exceeded two seconds")
                child.terminate(); shotKillSent = true
            } else if now - shotStarted > 3 { Darwin.kill(child.processIdentifier, SIGKILL) }
            return
        }
        defer { screenshot = nil; shotPath = nil }
        guard let pending = shotPath else { return }
        if child.terminationStatus == 0 {
            do {
                let attrs = try FileManager.default.attributesOfItem(atPath: pending.path)
                let count = (attrs[.size] as? NSNumber)?.intValue ?? 0
                try require(count > 0 && count <= 4 * 1024 * 1024, "Screenshot missing or larger than 4 MiB")
                let destination = output.appendingPathComponent(String(format: "frames/%02d.png", shotSlot))
                if FileManager.default.fileExists(atPath: destination.path) { try FileManager.default.removeItem(at: destination) }
                try FileManager.default.moveItem(at: pending, to: destination)
                frames[shotSlot] = ["file": String(format: "frames/%02d.png", shotSlot), "sequence": shotNumber,
                    "startedElapsedMs": (shotStarted - began) * 1000, "completed": stamp(), "bytes": count]
            } catch { failure("screencapture", String(describing: error)) }
        } else { failure("screencapture", "Owned screenshot child exited " + String(child.terminationStatus)) }
        try? FileManager.default.removeItem(at: pending)
    }
    func startScreenshot(_ now: Double) {
        captureAllowed = CGPreflightScreenCaptureAccess()
        guard captureAllowed else { return }
        shotNumber += 1; shotSlot = (shotNumber - 1) % 32; shotStarted = now; shotKillSent = false
        let pending = output.appendingPathComponent("frames/pending.png")
        let child = Process(); child.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
        child.arguments = ["-x", "-m", "-t", "png", pending.path]
        child.standardOutput = FileHandle.nullDevice; child.standardError = FileHandle.nullDevice
        do { try child.run(); screenshot = child; shotPath = pending }
        catch { failure("screencapture", String(describing: error)) }
    }
    func flush() {
        do {
            try write("timeline.json", ["schema": 1, "intervalSeconds": 0.5, "maximumSnapshots": 128, "snapshots": snapshots])
            try write("mouse-events.json", ["schema": 1, "maximumEvents": 4096, "events": events,
                "meaning": "Passive session-tap observation, not delivery acknowledgement in the target application"])
            try write("status.json", ["schema": 1, "observerStarted": true, "pid": ProcessInfo.processInfo.processIdentifier,
                "startedAt": formatter.string(from: started), "updated": stamp(), "maxSeconds": maximum,
                "finished": finished, "nativeSupervisorPID": nativeSupervisorPID, "listenAlreadyAllowed": tapAllowed,
                "eventTap": tapStatus, "captureAlreadyAllowed": captureAllowed, "screenshotIntervalSeconds": 1,
                "screenshotSlots": 32, "frames": frames.values.sorted { ($0["sequence"] as? Int ?? 0) < ($1["sequence"] as? Int ?? 0) },
                "diagnosticsFailure": failures, "inputPosted": false, "permissionRequested": false])
        } catch { failure("write", String(describing: error)) }
    }
    func tick() {
        if finished { return }
        let now = ProcessInfo.processInfo.systemUptime
        if let data = try? Data(contentsOf: output.appendingPathComponent("native-process.json")),
           let info = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            nativeSupervisorPID = info["pid"] ?? NSNull()
        }
        pollScreenshot(now)
        snapshot()
        if now - began >= maximum || FileManager.default.fileExists(atPath: output.appendingPathComponent("stop-requested.json").path) {
            finished = true
            if let child = screenshot, child.isRunning {
                child.terminate()
                let stopDeadline = ProcessInfo.processInfo.systemUptime + 1
                while child.isRunning && ProcessInfo.processInfo.systemUptime < stopDeadline { Thread.sleep(forTimeInterval: 0.02) }
                if child.isRunning {
                    Darwin.kill(child.processIdentifier, SIGKILL)
                    let killDeadline = ProcessInfo.processInfo.systemUptime + 1
                    while child.isRunning && ProcessInfo.processInfo.systemUptime < killDeadline { Thread.sleep(forTimeInterval: 0.02) }
                    if child.isRunning { failure("screencaptureStop", "Owned screenshot child did not stop within two seconds") }
                }
                pollScreenshot(ProcessInfo.processInfo.systemUptime)
            }
            if let tap = eventTap { CFMachPortInvalidate(tap) }
            flush(); CFRunLoopStop(CFRunLoopGetCurrent()); return
        }
        if screenshot == nil && now >= nextShot { nextShot = now + 1; startScreenshot(now) }
        if now - lastFlush >= 2 { lastFlush = now; flush() }
    }
}

let observer = Observer(output: output, maximum: maximum)
do {
    try observer.start()
    let timer = Timer(timeInterval: 0.5, repeats: true) { _ in observer.tick() }
    RunLoop.current.add(timer, forMode: .common)
    CFRunLoopRun()
    timer.invalidate()
} catch {
    observer.failure("start", String(describing: error)); observer.finished = true; observer.flush()
    fputs("Passive observer failed to start: \(error)\n", stderr)
    exit(1)
}
