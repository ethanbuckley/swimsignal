import SwiftUI
import WidgetKit

// The widget reads what the app keeps in the shared App Group, and asks for a newer reading when it is redrawn.
struct Entry: TimelineEntry { let date: Date }
struct Source: TimelineProvider {
    init() { Font.register() }
    func placeholder(in: Context) -> Entry { Entry(date: .now) }
    func getSnapshot(in: Context, completion: @escaping (Entry) -> Void) { completion(Entry(date: .now)) }
    func getTimeline(in: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        Task {
            _ = await Live.refresh(saved: Live.shared.stringArray(forKey: "saved") ?? [], newerThan: Feed.shared.issuedRaw)
            Feed.shared.reload(saved: [])
            completion(Timeline(entries: [Entry(date: .now)], policy: .after(.now.addingTimeInterval(1800))))
        }
    }
}
/// The person's own waters, in their order.
private var mine: [Head] {
    (Live.shared.stringArray(forKey: "saved") ?? []).compactMap { Feed.shared.by[$0] }
}
struct TodayFace: View {
    @Environment(\.widgetFamily) private var family
    var body: some View {
        Group {
            if let first = mine.first {
                face(first)
            } else {
                Text("Save a water in SwimSignal").font(.fig(14)).foregroundStyle(Color.foam).padding(8)
            }
        }.containerBackground(Color.deep, for: .widget).widgetURL(
            mine.first.flatMap { URL(string: "swimsignal://place/\($0.id)") })
    }
    @ViewBuilder private func face(_ first: Head) -> some View {
        switch family {
        case .systemMedium: TableFace(heads: Array(mine.prefix(3)))
        case .systemLarge: LineFace(head: first)
        case .accessoryRectangular: LockRect(head: first)
        case .accessoryCircular: LockCircle(head: first)
        case .accessoryInline: Text("\(first.title): \(first.phrase(0).lowercased())")
        default: SmallFace(head: first)
        }
    }
}
@main struct SwimSignalWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "today", provider: Source()) { _ in TodayFace() }.configurationDisplayName(
            "Your waters"
        ).description("Today's risk, the hours ahead and five days.").supportedFamilies([
            .systemSmall, .systemMedium, .systemLarge, .accessoryRectangular, .accessoryCircular, .accessoryInline,
        ]).contentMarginsDisabled()
    }
}
