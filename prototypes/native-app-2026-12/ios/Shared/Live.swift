// The forecast as published, fetched and kept on the phone. With nothing kept, the copy inside the app is read.
// A request carries the app's name and nothing about the person or their places beyond the file asked for.
import Foundation

enum Live {
    static let group = "group.uk.co.swimsignal"
    /// Shared with the widget: which reading is kept, and which waters are saved.
    static let shared = UserDefaults(suiteName: group) ?? .standard
    /// `-feed <address>` reads from somewhere else, for a trial on a Mac.
    private static let base = URL(
        string: UserDefaults.standard.string(forKey: "feed") ?? "https://swimsignal.co.uk/app-feed/v0/")!
    /// A test or a screenshot holds one reading still, and asks the network for nothing.
    static let off = UserDefaults.standard.bool(forKey: "frozen")
    private static let folder: URL = {
        let root =
            FileManager.default.containerURL(forSecurityApplicationGroupIdentifier: group)
            ?? URL.applicationSupportDirectory
        return root.appending(path: "feed", directoryHint: .isDirectory)
    }()
    /// One reading to a folder, named for when it was issued. Files of two readings never mix.
    static var current: URL? {
        guard !off, let n = shared.string(forKey: "reading") else { return nil }
        return folder.appending(path: n, directoryHint: .isDirectory)
    }
    static func kept(_ name: String) -> Data? {
        current.flatMap { try? Data(contentsOf: $0.appending(path: "\(name).json")) }
    }

    private static func get(_ path: String) async throws -> Data {
        var r = URLRequest(
            url: base.appending(path: path), cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        r.setValue("SwimSignal/1.0", forHTTPHeaderField: "User-Agent")
        let (data, answer) = try await URLSession.shared.data(for: r)
        guard (answer as? HTTPURLResponse)?.statusCode == 200 else { throw URLError(.badServerResponse) }
        return data
    }
    /// A place's file, only if it belongs to the reading issued at that time.
    private static func place(_ id: String, issued: String) async throws -> Data {
        let data = try await get("place/\(id).json")
        guard try JSONDecoder().decode(Place.self, from: data).issued_at == issued else {
            throw URLError(.cannotDecodeContentData)
        }
        return data
    }

    /// Takes a newer reading, if one is published, with every saved water in it. All of it or none of it.
    static func refresh(saved: [String], newerThan issued: String) async -> Bool {
        guard !off else { return false }
        do {
            let index = try await get("index.json")
            let head = try JSONDecoder().decode(FeedIndex.self, from: index)
            guard head.schema == "swimsignal.app-feed", head.version.hasPrefix("0.1."),
                When.date(head.issued_at) > When.date(issued)
            else { return false }
            let hours = try await get("hours.json")
            _ = try JSONDecoder().decode(MapHours.self, from: hours)
            let name = head.issued_at.filter(\.isNumber)
            let dir = folder.appending(path: name, directoryHint: .isDirectory)
            try FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
            let there = Set(head.places.map(\.id))
            for id in Set(saved).intersection(there) {
                try await place(id, issued: head.issued_at).write(to: dir.appending(path: "\(id).json"))
            }
            try hours.write(to: dir.appending(path: "hours.json"), options: .atomic)
            try index.write(to: dir.appending(path: "index.json"), options: .atomic)
            shared.set(name, forKey: "reading")
            let old = (try? FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: nil)) ?? []
            for f in old where f.lastPathComponent != name { try? FileManager.default.removeItem(at: f) }
            return true
        } catch { return false }
    }

    /// One more place for the reading already kept, when it is opened or saved.
    static func fetch(_ id: String, issued: String) async {
        guard let dir = current, kept(id) == nil else { return }
        try? await place(id, issued: issued).write(to: dir.appending(path: "\(id).json"), options: .atomic)
    }
}
