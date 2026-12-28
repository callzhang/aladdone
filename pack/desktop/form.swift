// A make-believe order form as a native macOS program, for tests. After every change it writes what it really holds to the file given as first argument.
import AppKit
let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "/tmp/form.json"
class Form: NSObject, NSApplicationDelegate, NSTextFieldDelegate, NSTextViewDelegate {
  var w: NSWindow!; var T: [String: NSTextField] = [:]; let item = NSPopUpButton(), express = NSButton(checkboxWithTitle: "Express delivery", target: nil, action: nil), day = NSDatePicker(), note = NSTextView(); var saved = 0, deleted = 0; let told = NSTextField(labelWithString: " ")
  func write() {
    let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"
    var d: [String: Any] = ["Item": item.titleOfSelectedItem ?? "", "Express delivery": express.state == .on, "Delivery date": f.string(from: day.dateValue), "Note": note.string, "saved": saved, "deleted": deleted]
    for (k, v) in T { d[k] = v.stringValue }
    try? JSONSerialization.data(withJSONObject: d, options: [.sortedKeys]).write(to: URL(fileURLWithPath: out))
  }
  @objc func change() { write() }
  @objc func save() { saved += 1; told.stringValue = "Order \(saved) was saved."; write() }
  @objc func more() { told.stringValue = "In stock: 40 pieces" }
  @objc func nothing() { }
  @objc func remove() {          // asks in a window of its own, and the program waits for the answer
    let a = NSAlert(); a.messageText = "Really delete this order?"; a.addButton(withTitle: "Delete"); a.addButton(withTitle: "Keep")
    if a.runModal() == .alertFirstButtonReturn { deleted += 1; told.stringValue = "The order was deleted." }; write()
  }
  func controlTextDidChange(_ n: Notification) { write() }
  func textDidChange(_ n: Notification) { write() }
  func applicationDidFinishLaunching(_ n: Notification) {
    var rows: [[NSView]] = []
    for k in ["Customer", "Quantity"] { let t = NSTextField(); t.delegate = self; t.widthAnchor.constraint(equalToConstant: 260).isActive = true; T[k] = t; rows.append([NSTextField(labelWithString: k + ":"), t]) }
    item.addItems(withTitles: ["Choose an item", "Desk lamp", "Office chair", "Monitor arm", "Whiteboard"]); day.datePickerElements = .yearMonthDay; day.dateValue = Date(timeIntervalSince1970: 1_800_000_000)
    for (c, a) in [(item as NSControl, #selector(change)), (express, #selector(change)), (day, #selector(change))] { c.target = self; c.action = a }
    note.isRichText = false; note.delegate = self; let s = NSScrollView(frame: NSRect(x: 0, y: 0, width: 260, height: 60)); note.frame = s.bounds; s.documentView = note; s.heightAnchor.constraint(equalToConstant: 60).isActive = true; s.widthAnchor.constraint(equalToConstant: 260).isActive = true
    rows += [[NSTextField(labelWithString: "Item:"), item], [NSTextField(labelWithString: "Delivery date:"), day], [NSView(), express], [NSTextField(labelWithString: "Note:"), s], [NSView(), NSStackView(views: [NSButton(title: "Show details", target: self, action: #selector(more)), NSButton(title: "Save order", target: self, action: #selector(save))])], [NSView(), NSStackView(views: [NSButton(title: "Archive", target: self, action: #selector(nothing)), NSButton(title: "Delete order", target: self, action: #selector(remove))])], [NSView(), told]]
    let g = NSGridView(views: rows); g.rowSpacing = 10; g.translatesAutoresizingMaskIntoConstraints = false
    w = NSWindow(contentRect: NSRect(x: 200, y: 200, width: 460, height: 430), styleMask: [.titled, .closable], backing: .buffered, defer: false); w.title = "New order"; w.contentView!.addSubview(g)
    g.centerXAnchor.constraint(equalTo: w.contentView!.centerXAnchor).isActive = true; g.centerYAnchor.constraint(equalTo: w.contentView!.centerYAnchor).isActive = true
    w.makeKeyAndOrderFront(nil); write()
  }
}
let app = NSApplication.shared, d = Form(); app.delegate = d; app.setActivationPolicy(.regular); app.run()
