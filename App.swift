// The window of Pixel Desk. ./start builds it.
// It starts app.py, which says where its page is, and stops by itself when this app is gone.
import AppKit
import WebKit

final class App: NSObject, NSApplicationDelegate, WKNavigationDelegate, WKUIDelegate {
    let name = Bundle.main.object(forInfoDictionaryKey: "CFBundleName") as! String, folder = Bundle.main.object(forInfoDictionaryKey: "Folder") as! String
    let ground = NSColor(red: 0xF7 / 255, green: 0xF7 / 255, blue: 0xF8 / 255, alpha: 1) // --ground in app.html
    let server = Process(), alive = Pipe(), says = Pipe()
    var window: NSWindow!, web: WKWebView!

    func applicationDidFinishLaunching(_ note: Notification) {
        makeMenu()
        let settings = WKWebViewConfiguration()
        settings.mediaTypesRequiringUserActionForPlayback = []
        settings.preferences.isElementFullscreenEnabled = true
        web = WKWebView(frame: .zero, configuration: settings)
        web.navigationDelegate = self
        web.uiDelegate = self

        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1280, height: 860), styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        window.title = name
        window.titleVisibility = .hidden // the page says it
        window.titlebarAppearsTransparent = true
        window.backgroundColor = ground
        window.appearance = NSAppearance(named: .aqua)
        window.minSize = NSSize(width: 400, height: 500)
        window.isReleasedWhenClosed = false
        window.contentView = web
        window.center()
        window.setFrameAutosaveName("Dashboard")
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)

        server.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
        server.arguments = ["-B", Bundle.main.path(forResource: "app", ofType: "py")!]
        server.currentDirectoryURL = URL(fileURLWithPath: folder)
        server.standardInput = alive // app.py stops when this closes, also after a crash
        server.standardOutput = says
        server.standardError = says
        says.fileHandleForReading.readabilityHandler = { out in
            let data = out.availableData, line = String(decoding: data, as: UTF8.self)
            if data.isEmpty { out.readabilityHandler = nil }
            DispatchQueue.main.async { self.hear(line) }
        }
        do { try server.run() } catch { stop("This app cannot find your channel", "\(folder) has moved or is gone. Run ./start again with the new place.") }
    }

    /// The first thing app.py says is the address of the page, or what is wrong.
    func hear(_ line: String) {
        guard web.url == nil else { return }
        if line.hasPrefix("http://localhost:"), let page = URL(string: line.trimmingCharacters(in: .whitespacesAndNewlines)) { web.load(URLRequest(url: page)) }
        else { stop("\(name) does not start", line) }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ app: NSApplication) -> Bool { true }

    func stop(_ title: String, _ text: String) {
        let alert = NSAlert()
        alert.messageText = title
        alert.informativeText = text
        alert.runModal()
        NSApp.terminate(nil)
    }

    // Links to the channels open in the normal browser
    func webView(_ web: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url, url.host != "localhost" else { return decisionHandler(.allow) }
        if url.scheme == "https" { NSWorkspace.shared.open(url) }
        decisionHandler(.cancel)
    }

    func webView(_ web: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let alert = NSAlert()
        alert.messageText = message
        alert.addButton(withTitle: "OK")
        alert.addButton(withTitle: "Cancel")
        alert.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn) }
    }

    // Without these menus, the shortcuts for copy, paste, close and quit do nothing
    func makeMenu() {
        let bar = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String)]) {
            let menu = NSMenu(title: title), item = NSMenuItem()
            for (name, action, key) in items { menu.addItem(withTitle: name, action: action, keyEquivalent: key) }
            item.submenu = menu
            bar.addItem(item)
        }
        add(name, [("Hide \(name)", #selector(NSApplication.hide(_:)), "h"), ("Quit \(name)", #selector(NSApplication.terminate(_:)), "q")])
        add("Edit", [("Undo", Selector(("undo:")), "z"), ("Redo", Selector(("redo:")), "Z"), ("Cut", #selector(NSText.cut(_:)), "x"), ("Copy", #selector(NSText.copy(_:)), "c"),
                     ("Paste", #selector(NSText.paste(_:)), "v"), ("Select All", #selector(NSText.selectAll(_:)), "a")])
        add("View", [("Refresh", #selector(WKWebView.reload(_:)), "r")])
        add("Window", [("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"), ("Close", #selector(NSWindow.performClose(_:)), "w")])
        NSApp.mainMenu = bar
    }
}

/// For ./start: the picture as an icon of 1024 pixels.
func makeIcon(from picture: String, to file: String) {
    let icon = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 1024, pixelsHigh: 1024, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    let box = NSRect(x: 100, y: 100, width: 824, height: 824)
    guard let image = NSImage(contentsOfFile: picture) else { print("\(picture) is not a picture."); exit(1) }
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: icon)
    NSGraphicsContext.current!.imageInterpolation = .none
    NSBezierPath(roundedRect: box, xRadius: 185, yRadius: 185).addClip()
    image.draw(in: box)
    try! icon.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: file))
}

if CommandLine.arguments.count == 4, CommandLine.arguments[1] == "--icon" {
    makeIcon(from: CommandLine.arguments[2], to: CommandLine.arguments[3])
    exit(0)
}
let app = NSApplication.shared, delegate = App()
app.delegate = delegate
app.setActivationPolicy(.regular)
app.run()
