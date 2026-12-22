import Foundation

/// A request from the CLI (or any script) to grab the human's attention:
/// a topmost message card plus pulsating screen borders. Written as a queued
/// JSON handoff, announced via the Darwin notification
/// `com.steipete.nameplate.attention`.
public struct AttentionRequest: Codable, Equatable, Sendable {
    public struct DrainResult: Sendable {
        public var pending: [AttentionRequest]
        public var expired: [AttentionRequest]
    }

    /// Correlates a request with its acknowledgment when the sender waits.
    public var id: String?
    public var title: String?
    public var message: String
    /// Seconds the alert stays up without interaction. Nil stays until dismissed.
    public var duration: Double?
    /// Optional hex border color; defaults to the Mac's identity color.
    public var color: String?
    /// Written by the sender; requests older than `maxAge` are ignored so a
    /// login-time launch does not replay an hours-old alert.
    public var createdAt: Date?

    public init(
        id: String? = nil,
        title: String? = nil,
        message: String,
        duration: Double? = nil,
        color: String? = nil,
        createdAt: Date? = nil)
    {
        self.id = id
        self.title = title
        self.message = message
        self.duration = duration
        self.color = color
        self.createdAt = createdAt
    }

    public static let maxAge: TimeInterval = 120

    public static let notificationName = "com.steipete.nameplate.attention"

    public static var handoffDirectory: URL {
        FileManager.default.homeDirectoryForCurrentUser
            .appending(path: "Library/Application Support/Nameplate/AttentionRequests")
    }

    public static var legacyHandoffURL: URL {
        FileManager.default.homeDirectoryForCurrentUser
            .appending(path: "Library/Application Support/Nameplate/attention.json")
    }

    public static func handoffURL(
        in directory: URL = handoffDirectory,
        now: Date = Date(),
        uuid: UUID = UUID()) -> URL
    {
        let microseconds = Int64((now.timeIntervalSince1970 * 1_000_000).rounded())
        return directory.appending(path: "attention-\(microseconds)-\(uuid.uuidString).json")
    }

    public func write() throws {
        try self.writeQueued()
    }

    public func writeQueued(
        to directory: URL = handoffDirectory,
        now: Date = Date(),
        uuid: UUID = UUID()) throws
    {
        try self.write(to: Self.handoffURL(in: directory, now: now, uuid: uuid))
    }

    public func write(to url: URL) throws {
        try FileManager.default.createDirectory(
            at: url.deletingLastPathComponent(),
            withIntermediateDirectories: true)
        let data = try JSONEncoder().encode(self)
        try data.write(to: url, options: .atomic)
    }

    public func isFresh(at now: Date = Date()) -> Bool {
        guard let createdAt else { return true }
        return abs(now.timeIntervalSince(createdAt)) <= Self.maxAge
    }

    public func wasCreated(after cutoff: Date) -> Bool {
        self.createdAt.map { $0 > cutoff } ?? false
    }

    /// Reads and removes the pending request (one-shot handoff). Stale
    /// requests are consumed but not returned.
    public static func consume(from url: URL = legacyHandoffURL, now: Date = Date()) -> AttentionRequest? {
        guard let request = self.readAndRemove(from: url) else { return nil }
        guard request.isFresh(at: now) else { return nil }
        return request
    }

    public static func drainAll(
        from directory: URL = handoffDirectory,
        legacyURL: URL? = legacyHandoffURL,
        now: Date = Date()) -> DrainResult
    {
        var pending: [AttentionRequest] = []
        var expired: [AttentionRequest] = []
        for url in self.requestURLs(in: directory, legacyURL: legacyURL) {
            guard let request = self.readAndRemove(from: url) else { continue }
            if request.isFresh(at: now) {
                pending.append(request)
            } else {
                expired.append(request)
            }
        }
        return DrainResult(pending: pending, expired: expired)
    }

    public static func consumeAll(
        from directory: URL = handoffDirectory,
        legacyURL: URL? = legacyHandoffURL,
        now: Date = Date()) -> [AttentionRequest]
    {
        self.drainAll(from: directory, legacyURL: legacyURL, now: now).pending
    }

    private static func requestURLs(in directory: URL, legacyURL: URL?) -> [URL] {
        let files = (try? FileManager.default.contentsOfDirectory(
            at: directory, includingPropertiesForKeys: nil)) ?? []
        let queued = files.filter {
            $0.pathExtension == "json" && $0.lastPathComponent.hasPrefix("attention-")
        }.sorted { $0.lastPathComponent < $1.lastPathComponent }
        return [legacyURL].compactMap { $0 } + queued
    }

    private static func readAndRemove(from url: URL, upTo cutoff: Date? = nil) -> AttentionRequest? {
        guard let data = try? Data(contentsOf: url) else { return nil }
        var request = try? JSONDecoder().decode(AttentionRequest.self, from: data)
        if request?.createdAt == nil {
            request?.createdAt = try? url.resourceValues(forKeys: [.contentModificationDateKey])
                .contentModificationDate
        }
        if let cutoff, request?.wasCreated(after: cutoff) == true { return nil }

        // The app and the dismiss command can read the same file. Only the remover owns it.
        do {
            try FileManager.default.removeItem(at: url)
            return request
        } catch {
            return nil
        }
    }

    public static func discardAll(
        upTo cutoff: Date,
        from directory: URL = AttentionRequest.handoffDirectory,
        legacyURL: URL? = AttentionRequest.legacyHandoffURL)
    {
        for url in self.requestURLs(in: directory, legacyURL: legacyURL) {
            guard let id = self.readAndRemove(from: url, upTo: cutoff)?.id else { continue }
            do {
                try AttentionAck(id: id, outcome: .autoDismissed).write()
            } catch {
                NSLog("Nameplate: writing attention acknowledgment failed: \(error)")
            }
        }
    }
}

public struct AttentionDismissal: Codable, Sendable {
    public var createdAt: Date

    public static let notificationName = "com.steipete.nameplate.attention.dismiss.cutoff"

    public init(createdAt: Date) {
        self.createdAt = createdAt
    }

    public static var handoffURL: URL {
        FileManager.default.homeDirectoryForCurrentUser
            .appending(path: "Library/Application Support/Nameplate/attention-dismissal.json")
    }

    public func write(to url: URL = Self.handoffURL) throws {
        try FileManager.default.createDirectory(
            at: url.deletingLastPathComponent(),
            withIntermediateDirectories: true)
        try JSONEncoder().encode(self).write(to: url, options: .atomic)
    }

    public static func read(from url: URL = Self.handoffURL) -> AttentionDismissal? {
        guard let data = try? Data(contentsOf: url) else { return nil }
        return try? JSONDecoder().decode(AttentionDismissal.self, from: data)
    }
}
