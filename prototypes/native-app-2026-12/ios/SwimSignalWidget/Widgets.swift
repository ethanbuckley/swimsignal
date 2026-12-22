import SwiftUI
import WidgetKit

// The feed is bundled with the extension here. A release reads the copy the app saves in a shared App Group.
struct Entry: TimelineEntry { let date: Date }
struct Source: TimelineProvider {
    init() { Font.register() }
    func placeholder(in: Context) -> Entry { Entry(date: .now) }
    func getSnapshot(in: Context, completion: @escaping (Entry) -> Void) { completion(Entry(date: .now)) }
    func getTimeline(in: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        Feed.shared.set(.live, saved: [])
        completion(Timeline(entries: [Entry(date: .now)], policy: .after(.now.addingTimeInterval(1800))))
    }
}
private let first = Feed.shared.by["wharfe-burnsall"]!
private let mine = ["wharfe-burnsall", "bw-ukd1203-45650", "grasmere"].compactMap { Feed.shared.by[$0] }
struct TodayFace: View {
    @Environment(\.widgetFamily) private var family
    var body: some View {
        Group {
            switch family {
            case .systemMedium: TableFace(heads: mine)
            case .systemLarge: LineFace(head: first)
            case .accessoryRectangular: LockRect(head: first)
            case .accessoryCircular: LockCircle(head: first)
            case .accessoryInline: Text("\(first.title): \(first.phrase(0).lowercased())")
            default: SmallFace(head: first)
            }
        }.containerBackground(Color.deep, for: .widget).widgetURL(URL(string: "swimsignal://place/\(first.id)"))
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
