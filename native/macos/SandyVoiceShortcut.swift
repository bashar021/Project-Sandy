// Local-only global push-to-talk trigger for the Sandy CLI.
//
// This helper has no microphone, network, model, database, or execution
// access.  On the user-configured Carbon hotkey it emits a single fixed token
// to stdout, where the owning CLI decides whether to begin its already
// authorized bounded capture path.

import Carbon
import Foundation

let trigger = "SANDY_LOCAL_VOICE_TRIGGER\n"
var hotKey: EventHotKeyRef?
var eventSpec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))

let handler: EventHandlerUPP = { _, _, _ in
    FileHandle.standardOutput.write(trigger.data(using: .utf8)!)
    FileHandle.standardOutput.synchronizeFile()
    return noErr
}

let handlerStatus = InstallEventHandler(
    GetApplicationEventTarget(),
    handler,
    1,
    &eventSpec,
    nil,
    nil
)
guard handlerStatus == noErr else { exit(2) }

var identifier = EventHotKeyID(signature: OSType(0x53414E44), id: 1) // SAND
let registration = RegisterEventHotKey(
    UInt32(kVK_Space),
    UInt32(controlKey | optionKey),
    identifier,
    GetApplicationEventTarget(),
    0,
    &hotKey
)
guard registration == noErr else { exit(3) }
RunLoop.main.run()
