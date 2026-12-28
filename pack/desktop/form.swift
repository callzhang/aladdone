// A make-believe order form as a native macOS program, for tests. After every change it writes what it really holds to the file given as first argument.
import AppKit
let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "/tmp/form.json"
class Form: NSObject, NSApplicationDelegate, NSTextFieldDelegate, NSTextViewDelegate {
  var w: NSWindow!; var T: [String: NSTextField] = [:]; let item = NSPopUpButton(), express = NSButton(checkboxWithTitle: "Express delivery", target: nil, action: nil), day = NSDatePicker(), note = NSTextView(); var saved = 0
  func write() {
    let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"
    var d: [String: Any] = ["Item": item.titleOfSelectedItem ?? "", "Express delivery": express.state == .on, "Delivery date": f.string(from: day.dateValue), "Note": note.string, "saved": saved]
    for (k, v) in T { d[k] = v.stringValue }
    try? JSONSerialization.data(withJSONObject: d, options: [.sortedKeys]).write(to: URL(fileURLWithPath: out))
  }
  @objc func change() { write() }
  @objc func save() { saved += 1; write() }
  func controlTextDidChange(_ n: Notification) { write() }
  func textDidChange(_ n: Notification) { write() }
  func applicationDidFinishLaunching(_ n: Notification) {
    var rows: [[NSView]] = []
    for k in ["Customer", "Quantity"] { let t = NSTextField(); t.delegate = self; t.widthAnchor.constraint(equalToConstant: 260).isActive = true; T[k] = t; rows.append([NSTextField(labelWithString: k + ":"), t]) }
    item.addItems(withTitles: ["Choose an item", "Desk lamp", "Office chair", "Monitor arm", "Whiteboard"]); day.datePickerElements = .yearMonthDay; day.dateValue = Date(timeIntervalSince1970: 1_800_000_000)
    for (c, a) in [(item as NSControl, #selector(change)), (express, #selector(change)), (day, #selector(change))] { c.target = self; c.action = a }
    note.isRichText = false; note.delegate = self; let s = NSScrollView(frame: NSRect(x: 0, y: 0, width: 260, height: 60)); note.frame = s.bounds; s.documentView = note; s.heightAnchor.constraint(equalToConstant: 60).isActive = true; s.widthAnchor.constraint(equalToConstant: 260).isActive = true
    rows += [[NSTextField(labelWithString: "Item:"), item], [NSTextField(labelWithString: "Delivery date:"), day], [NSView(), express], [NSTextField(labelWithString: "Note:"), s], [NSView(), NSButton(title: "Save order", target: self, action: #selector(save))]]
    let g = NSGridView(views: rows); g.rowSpacing = 10; g.translatesAutoresizingMaskIntoConstraints = false
    w = NSWindow(contentRect: NSRect(x: 200, y: 200, width: 460, height: 360), styleMask: [.titled, .closable], backing: .buffered, defer: false); w.title = "New order"; w.contentView!.addSubview(g)
    g.centerXAnchor.constraint(equalTo: w.contentView!.centerXAnchor).isActive = true; g.centerYAnchor.constraint(equalTo: w.contentView!.centerYAnchor).isActive = true
    w.makeKeyAndOrderFront(nil); write()
  }
}
let app = NSApplication.shared, d = Form(); app.delegate = d; app.setActivationPolicy(.regular); app.run()
