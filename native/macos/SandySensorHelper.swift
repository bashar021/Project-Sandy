// Sandy Phase 4 Slice 5 — minimal supervised native helper.
//
// This executable is intentionally a narrow JSON-lines child-process helper.
// It has no network listener, no shell execution, and no arbitrary file API.
// Sandy Core remains the authorization authority. The helper only reports
// native capability state and performs work for a session-bound request.

import AVFoundation
import CoreAudio
import CoreGraphics
import CoreLocation
import Foundation

let protocolVersion = 1
let allowedOperations: Set<String> = ["discover", "permission_status", "request_permission", "start", "stop", "cancel"]

func string(_ value: Any?) -> String? { value as? String }
func array(_ value: Any?) -> [String] { (value as? [Any] ?? []).compactMap { $0 as? String } }

func response(_ requestID: String, _ status: String, _ fields: [String: Any] = [:]) {
    var result: [String: Any] = ["version": protocolVersion, "request_id": requestID, "status": status]
    fields.forEach { result[$0.key] = $0.value }
    if JSONSerialization.isValidJSONObject(result), let data = try? JSONSerialization.data(withJSONObject: result) {
        FileHandle.standardOutput.write(data)
        FileHandle.standardOutput.write(Data([10]))
    }
}

func osStatus(_ capability: String) -> String {
    if capability.hasPrefix("screen.") {
        return CGPreflightScreenCaptureAccess() ? "granted" : "denied"
    }
    if capability.hasPrefix("audio.") || capability.hasPrefix("microphone.") {
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .authorized: return "granted"
        case .denied: return "denied"
        case .restricted: return "restricted"
        case .notDetermined: return "undetermined"
        @unknown default: return "unknown"
        }
    }
    if capability.hasPrefix("location.") {
        switch CLLocationManager().authorizationStatus {
        case .authorized, .authorizedAlways, .authorizedWhenInUse: return "granted"
        case .denied: return "denied"
        case .restricted: return "restricted"
        case .notDetermined: return "undetermined"
        @unknown default: return "unknown"
        }
    }
    return "unsupported"
}

func discover(_ capability: String) -> ([String], [[String: Any]]) {
    if capability.hasPrefix("screen.") {
        var count: UInt32 = 0
        var displays = [CGDirectDisplayID](repeating: 0, count: 32)
        guard CGGetActiveDisplayList(32, &displays, &count) == .success else { return ([], []) }
        let devices = displays.prefix(Int(count)).map { id in
            ["device_id": "display-\(id)", "device_type": "display", "capabilities": ["screen.capture"], "native_id": Int(id)] as [String: Any]
        }
        return (devices.map { $0["device_id"] as! String }, devices)
    }
    if capability.hasPrefix("audio.") || capability.hasPrefix("microphone.") {
        let discovery = AVCaptureDevice.DiscoverySession(deviceTypes: [.microphone, .external], mediaType: .audio, position: .unspecified)
        let defaultID = AVCaptureDevice.default(for: .audio)?.uniqueID
        let devices = discovery.devices.map { device in
            [
                "device_id": "microphone-\(device.uniqueID)",
                "device_type": "microphone",
                "capabilities": ["audio.capture"],
                "name": device.localizedName,
                "is_default": device.uniqueID == defaultID,
            ] as [String: Any]
        }
        return (devices.map { $0["device_id"] as! String }, devices)
    }
    if capability.hasPrefix("location.") {
        return (["location-provider"], [["device_id": "location-provider", "device_type": "location_provider", "capabilities": ["location.observe"]]])
    }
    return ([], [])
}

func audioDeviceID(for opaqueDeviceID: String) -> AudioDeviceID? {
    let prefix = "microphone-"
    guard opaqueDeviceID.hasPrefix(prefix) else { return nil }
    let uniqueID = String(opaqueDeviceID.dropFirst(prefix.count))
    var address = AudioObjectPropertyAddress(
        mSelector: kAudioHardwarePropertyDevices,
        mScope: kAudioObjectPropertyScopeGlobal,
        mElement: kAudioObjectPropertyElementMain
    )
    var size: UInt32 = 0
    guard AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size) == noErr else { return nil }
    let count = Int(size) / MemoryLayout<AudioDeviceID>.size
    var devices = [AudioDeviceID](repeating: 0, count: count)
    guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &address, 0, nil, &size, &devices) == noErr else { return nil }
    for device in devices {
        var uidAddress = AudioObjectPropertyAddress(
            mSelector: kAudioDevicePropertyDeviceUID,
            mScope: kAudioObjectPropertyScopeGlobal,
            mElement: kAudioObjectPropertyElementMain
        )
        var uid: Unmanaged<CFString>?
        var uidSize = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        guard AudioObjectGetPropertyData(device, &uidAddress, 0, nil, &uidSize, &uid) == noErr,
              let value = uid?.takeUnretainedValue() as String? else { continue }
        if value == uniqueID { return device }
    }
    return nil
}

func boundedAudioCapture(seconds: Int, deviceID: String, outputPath: String?) throws -> String {
    guard let nativeDeviceID = audioDeviceID(for: deviceID) else {
        throw NSError(domain: "SandySensorHelper", code: 10, userInfo: [NSLocalizedDescriptionKey: "requested microphone endpoint is unavailable"])
    }
    let engine = AVAudioEngine()
    let input = engine.inputNode
    guard let audioUnit = input.audioUnit else {
        throw NSError(domain: "SandySensorHelper", code: 11, userInfo: [NSLocalizedDescriptionKey: "microphone audio unit is unavailable"])
    }
    var selectedDeviceID = nativeDeviceID
    let deviceSize = UInt32(MemoryLayout<AudioDeviceID>.size)
    let setResult = AudioUnitSetProperty(
        audioUnit,
        kAudioOutputUnitProperty_CurrentDevice,
        kAudioUnitScope_Global,
        0,
        &selectedDeviceID,
        deviceSize
    )
    guard setResult == noErr else {
        throw NSError(domain: "SandySensorHelper", code: 12, userInfo: [NSLocalizedDescriptionKey: "exact microphone endpoint binding failed"])
    }
    let format = input.outputFormat(forBus: 0)
    let path = outputPath ?? "/tmp/sandy-audio-\(UUID().uuidString).caf"
    guard path.hasPrefix("/tmp/sandy-audio-") && !path.dropFirst("/tmp/sandy-audio-".count).contains("/") else {
        throw NSError(domain: "SandySensorHelper", code: 13, userInfo: [NSLocalizedDescriptionKey: "audio artifact path is outside the bounded temporary area"])
    }
    let file = try AVAudioFile(forWriting: URL(fileURLWithPath: path), settings: format.settings)
    input.installTap(onBus: 0, bufferSize: 4096, format: format) { buffer, _ in
        try? file.write(from: buffer)
    }
    engine.prepare()
    try engine.start()
    RunLoop.current.run(until: Date(timeIntervalSinceNow: Double(seconds)))
    engine.stop()
    input.removeTap(onBus: 0)
    return path
}

final class OneShotLocationDelegate: NSObject, CLLocationManagerDelegate {
    var location: CLLocation?
    var failure: String?

    func locationManager(_ manager: CLLocationManager, didUpdateLocations locations: [CLLocation]) {
        location = locations.last
        manager.stopUpdatingLocation()
    }

    func locationManager(_ manager: CLLocationManager, didFailWithError error: Error) {
        failure = String(describing: error)
    }
}

func boundedLocation(seconds: Int) -> [String: Any] {
    let manager = CLLocationManager()
    let delegate = OneShotLocationDelegate()
    manager.delegate = delegate
    manager.desiredAccuracy = kCLLocationAccuracyHundredMeters
    manager.requestLocation()
    RunLoop.current.run(until: Date(timeIntervalSinceNow: Double(seconds)))
    guard let location = delegate.location else {
        return ["reason": delegate.failure ?? "location timeout"]
    }
    return [
        "latitude": location.coordinate.latitude,
        "longitude": location.coordinate.longitude,
        "accuracy_meters": location.horizontalAccuracy,
        "observed_at": ISO8601DateFormatter().string(from: location.timestamp),
        "precision": "approximate",
    ]
}

func requestPermission(_ capability: String, timeout: TimeInterval = 30) -> String {
    // This operation is called only by an explicit Sandy UI/CLI consent path.
    // It never starts a capture, and it is intentionally unavailable through
    // model text, provider data, or a background operation.
    if capability.hasPrefix("audio.") || capability.hasPrefix("microphone.") {
        let current = AVCaptureDevice.authorizationStatus(for: .audio)
        if current == .authorized || current == .denied || current == .restricted {
            return osStatus(capability)
        }
        let semaphore = DispatchSemaphore(value: 0)
        AVCaptureDevice.requestAccess(for: .audio) { _ in semaphore.signal() }
        let deadline = Date(timeIntervalSinceNow: timeout)
        while Date() < deadline {
            if semaphore.wait(timeout: .now()) == .success { break }
            RunLoop.current.run(until: Date(timeIntervalSinceNow: 0.05))
        }
        return osStatus(capability)
    }
    return "unsupported"
}

func handle(_ object: [String: Any]) {
    guard let requestID = string(object["request_id"]),
          object["version"] as? Int == protocolVersion,
          let operation = string(object["operation"]), allowedOperations.contains(operation),
          let capability = string(object["capability"]) else {
        response(string(object["request_id"]) ?? "unknown", "failed", ["reason": "invalid request"])
        return
    }
    if ["start", "stop", "cancel"].contains(operation) && string(object["authorization_reference"]) == nil {
        response(requestID, "denied", ["reason": "session authorization reference required"])
        return
    }
    if operation == "discover" {
        let (_, devices) = discover(capability)
        response(requestID, devices.isEmpty ? "unavailable" : "ok", ["devices": devices])
        return
    }
    if operation == "permission_status" {
        response(requestID, osStatus(capability), ["permission_state": osStatus(capability)])
        return
    }
    if operation == "request_permission" {
        response(requestID, requestPermission(capability), ["permission_state": osStatus(capability)])
        return
    }
    if operation == "start" {
        let duration = object["duration_seconds"] as? Int ?? 0
        guard duration > 0 && duration <= 3600 else {
            response(requestID, "denied", ["reason": "duration outside bounded range"])
            return
        }
        let status = osStatus(capability)
        guard status == "granted" else { response(requestID, status, ["reason": "native permission is not granted"]); return }
        do {
            if capability.hasPrefix("audio.") || capability.hasPrefix("microphone.") {
                let deviceIDs = array(object["device_ids"])
                guard deviceIDs.count == 1 else {
                    response(requestID, "denied", ["reason": "exactly one microphone endpoint is required"])
                    return
                }
                let target = object["target"] as? [String: Any]
                let outputPath = target?["artifact_path"] as? String
                let path = try boundedAudioCapture(seconds: duration, deviceID: deviceIDs[0], outputPath: outputPath)
                response(requestID, "ok", ["artifact_path": path, "capture_type": "bounded_audio"])
                return
            }
            if capability.hasPrefix("location.") {
                let observation = boundedLocation(seconds: min(duration, 10))
                if observation["latitude"] == nil {
                    response(requestID, "failed", observation)
                } else {
                    response(requestID, "ok", ["observation": observation, "capture_type": "location_once"])
                }
                return
            }
            response(requestID, "unsupported", ["reason": "native acquisition is unsupported for this capability"])
        } catch {
            response(requestID, "failed", ["reason": String(describing: error)])
        }
        return
    }
    response(requestID, "ok", ["termination": "confirmed"])
}

while let line = readLine() {
    guard let data = line.data(using: .utf8),
          let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
        response("unknown", "failed", ["reason": "invalid json"])
        continue
    }
    handle(object)
}
