// The waterline: hours stand on it and the day's level hangs under it, across the whole of its day.
import SwiftUI

struct Wave: Shape {
    func path(in r: CGRect) -> Path {
        func p(_ x: CGFloat, _ y: CGFloat) -> CGPoint {
            CGPoint(x: r.minX + x / 393 * r.width, y: r.minY + y / 22 * 22)
        }
        var w = Path()
        w.move(to: p(0, 12))
        w.addCurve(to: p(140, 10), control1: p(50, 2), control2: p(90, 2))
        w.addCurve(to: p(290, 12), control1: p(190, 18), control2: p(240, 20))
        w.addCurve(to: p(393, 2 + 6), control1: p(340, 4), control2: p(360, 4))
        w.addLine(to: CGPoint(x: r.maxX, y: r.maxY))
        w.addLine(to: CGPoint(x: r.minX, y: r.maxY))
        w.closeSubpath()
        return w
    }
}

struct Waterline: View {
    let hours: [Hour], days: [DayLevel], light: [Hourly.Light]
    var px: CGFloat = 15, up: CGFloat = 172, dn: CGFloat = 74, labels = true, every = 3, onWater = false
    @Environment(\.colorScheme) private var scheme
    var body: some View {
        Canvas { g, size in
            let ink = onWater ? Color.foam : Color.ink
            let dim = onWater ? Color.foamDim : Color.dim
            let night = onWater || scheme == .dark
            let top: CGFloat = labels ? 56 : 6
            let room = max(18, up - top - (labels ? 52 : 24))
            let gmax = max(40, hours.compactMap(\.gust).max() ?? 40)
            let rmax = max(2, hours.compactMap(\.rain).max() ?? 2)
            func y(_ v: Double) -> CGFloat { top + (1 - v / gmax) * room }
            var runs: [(day: String, a: Int, b: Int)] = []
            for (i, h) in hours.enumerated() {
                if runs.last?.day == h.day { runs[runs.count - 1].b = i + 1 } else { runs.append((h.day, i, i + 1)) }
            }
            for (k, r) in runs.enumerated() {
                let x0 = CGFloat(r.a) * px
                let x1 = CGFloat(r.b) * px
                let h0 = Double(hours[r.a].hh) ?? 0
                if let l = light.first(where: { $0.date == r.day }) {
                    let f = { (m: Double) in min(x1, max(x0, x0 + (m / 60 - h0) * px)) }
                    let a = f(When.mins(l.sunrise))
                    let b = f(When.mins(l.sunset))
                    if b > a {
                        g.fill(
                            Path(CGRect(x: a, y: 0, width: b - a, height: up)),
                            with: .color(night ? Color(hex: 0x8fdadb).opacity(0.08) : .white.opacity(0.6)))
                    }
                }
                if k > 0 {
                    g.stroke(
                        Path {
                            $0.move(to: CGPoint(x: x0, y: 0))
                            $0.addLine(to: CGPoint(x: x0, y: up))
                        }, with: .color(dim.opacity(0.35)))
                }
                if let lv = days.first(where: { $0.date == r.day })?.level {
                    let h = lv.depth * (dn - 4)
                    g.fill(
                        Path(CGRect(x: x0 + 1, y: up, width: x1 - x0 - 2, height: h)),
                        with: .color(lv.fill(true).opacity(0.22)))
                    g.stroke(
                        Path {
                            $0.move(to: CGPoint(x: x0 + 1, y: up + h))
                            $0.addLine(to: CGPoint(x: x1 - 1, y: up + h))
                        }, with: .color(lv.fill(true)), style: StrokeStyle(lineWidth: 2.5, dash: [5, 4]))
                } else {
                    g.stroke(
                        Path(
                            roundedRect: CGRect(x: x0 + 2, y: up + 3, width: x1 - x0 - 4, height: 12), cornerRadius: 4),
                        with: .color(Color.foamDim.opacity(0.7)), style: StrokeStyle(lineWidth: 1, dash: [2, 3]))
                }
            }
            func line(_ v: [Double?]) -> Path {
                Path { p in
                    var on = false
                    var last = CGPoint.zero
                    for (i, x) in v.enumerated() {
                        guard let x else {
                            on = false
                            continue
                        }
                        let q = CGPoint(x: (CGFloat(i) + 0.5) * px, y: y(x))
                        if on {
                            let m = (last.x + q.x) / 2
                            p.addCurve(to: q, control1: CGPoint(x: m, y: last.y), control2: CGPoint(x: m, y: q.y))
                        } else {
                            p.move(to: q)
                        }
                        on = true
                        last = q
                    }
                }
            }
            g.stroke(
                line(hours.map(\.gust)), with: .color(ink.opacity(0.75)),
                style: StrokeStyle(lineWidth: 1.2, lineCap: .round, dash: [1, 3]))
            g.stroke(line(hours.map(\.wind)), with: .color(ink), lineWidth: 1.8)
            for (i, h) in hours.enumerated() {
                let x = (CGFloat(i) + 0.5) * px
                if let r = h.rain, r >= 0.05 {
                    let t = max(2, r / rmax * (labels ? 34 : 20))
                    g.fill(
                        Path(
                            roundedRect: CGRect(x: CGFloat(i) * px + 1.5, y: up - t, width: px - 3, height: t),
                            cornerRadius: 1.5), with: .color(.rain))
                }
                guard labels, (Int(h.hh) ?? 1) % every == 0 else { continue }
                g.draw(Text(h.hh).font(.fig(11)).foregroundStyle(dim), at: CGPoint(x: x, y: 8))
                if let a = h.air {
                    g.draw(Text("\(a.whole)°").font(.fig(12, .semibold)).foregroundStyle(ink), at: CGPoint(x: x, y: 24))
                }
                if let f = h.from {
                    var c = g
                    c.translateBy(x: x, y: 41)
                    c.rotate(by: .degrees(f))
                    c.stroke(
                        Path {
                            $0.move(to: CGPoint(x: 0, y: -5))
                            $0.addLine(to: CGPoint(x: 0, y: 5))
                            $0.move(to: CGPoint(x: -3, y: 2))
                            $0.addLine(to: CGPoint(x: 0, y: 5.5))
                            $0.addLine(to: CGPoint(x: 3, y: 2))
                        }, with: .color(dim), style: StrokeStyle(lineWidth: 1.3, lineCap: .round, lineJoin: .round))
                }
            }
            g.stroke(
                Path {
                    $0.move(to: CGPoint(x: 0, y: up))
                    $0.addLine(to: CGPoint(x: size.width, y: up))
                }, with: .color(ink), lineWidth: 1.5)
        }
        .frame(width: CGFloat(hours.count) * px, height: up + dn).accessibilityHidden(true)
    }
}

/// Five days hanging from one line, deeper for higher. The word is always beside it.
struct Marks: View {
    let days: [DayLevel]
    var height: CGFloat = 26, onDark = true, mono = false
    var selected: Int? = nil
    var body: some View {
        HStack(alignment: .top, spacing: 2) {
            ForEach(Array(days.enumerated()), id: \.offset) { i, d in
                if let l = d.level {
                    UnevenRoundedRectangle(bottomLeadingRadius: 3, bottomTrailingRadius: 3).fill(
                        mono ? .white : l.fill(onDark)
                    ).opacity(selected == nil || selected == i ? 1 : 0.5).frame(height: l.depth * height + 3)
                } else {
                    RoundedRectangle(cornerRadius: 3).stroke(style: StrokeStyle(lineWidth: 1, dash: [2, 2])).frame(
                        height: 8
                    ).opacity(0.6)
                }
            }
        }.frame(height: height + 4, alignment: .top).overlay(alignment: .top) { Rectangle().frame(height: 1.5) }
            .accessibilityElement().accessibilityLabel(
                days.map { "\(Feed.shared.name($0.date, long: true)) \($0.level?.rawValue ?? "no forecast")" }.joined(
                    separator: ", "))
    }
}
struct Buoy<C: View>: View {
    @ViewBuilder let content: C
    var body: some View {
        content.font(.fig(14, .semibold)).monospacedDigit().foregroundStyle(Color(hex: 0x0c2a30)).padding(
            .horizontal, 13
        ).frame(height: 31).background(.white, in: Capsule()).shadow(color: .deeper.opacity(0.35), radius: 6, y: 2)
            .fixedSize()
    }
}
