// The widget faces, shared by the extension and by the app's own gallery page.
import SwiftUI

struct SmallFace: View {
    let head: Head
    var body: some View {
        ZStack(alignment: .bottom) {
            if let i = Feed.image(head.id) {
                Image(uiImage: i).resizable().scaledToFill().frame(
                    minWidth: 0, maxWidth: .infinity, minHeight: 0, maxHeight: .infinity
                ).clipped()
            } else {
                Color(hex: 0x0b6e78)
            }
            VStack(alignment: .leading, spacing: 0) {
                Text(head.title).font(.fig(13, .semibold)).lineLimit(1)
                if let c = Feed.shared.copyLine { Text(c).font(.fig(11)).foregroundStyle(Color.foamDim).lineLimit(2) }
                Text(head.official != nil ? "Official advice" : head.days[0].level?.word ?? "No level").font(
                    .fig(22, .bold)
                ).minimumScaleFactor(0.7).lineLimit(1).foregroundStyle(head.ink(0, true))
                Text(
                    head.official != nil
                        ? "Read it before you go"
                        : head.days[0].level == nil ? "for sewage spills today" : "risk, all today"
                ).font(.fig(12)).foregroundStyle(
                    Color.foamDim)
            }.foregroundStyle(Color.foam).padding(.horizontal, 14).padding(.top, 6).padding(.bottom, 12).frame(
                maxWidth: .infinity, alignment: .leading
            ).background(alignment: .top) {
                ZStack(alignment: .top) {
                    Color.deep.padding(.top, 8)
                    Wave().fill(Color.deep).frame(height: 24).offset(y: -8)
                }
            }
        }
    }
}
struct TableFace: View {
    let heads: [Head]
    var body: some View {
        VStack(alignment: .leading, spacing: 7) {
            HStack(spacing: 0) {
                Color.clear.frame(width: 108, height: 1)
                ForEach(Feed.shared.index.dates, id: \.self) {
                    Text(Feed.shared.name($0)).font(.fig(12)).foregroundStyle(Color.foamDim).frame(maxWidth: .infinity)
                }
            }
            ForEach(heads.prefix(3)) { p in
                HStack(alignment: .top, spacing: 0) {
                    Text(p.title).font(.fig(13.5, .semibold)).lineLimit(1).minimumScaleFactor(0.75).frame(
                        width: 104, alignment: .leading
                    ).padding(.trailing, 4)
                    if p.official != nil {
                        Text("Official advice. Read it first.").font(.fig(12.5, .semibold)).foregroundStyle(
                            p.ink(0, true)
                        )
                        .lineLimit(1).minimumScaleFactor(0.75).frame(maxWidth: .infinity, alignment: .leading)
                    } else {
                        Marks(days: p.days, height: 18)
                    }
                }
            }
            Text(Feed.shared.copyLine ?? "Sewage spill risk by day. Deeper is higher.").font(.fig(11.5))
                .foregroundStyle(Color.foamDim)
        }.foregroundStyle(Color.foam).padding(15).frame(maxWidth: .infinity, maxHeight: .infinity).background(
            Color.deep)
    }
}
struct LineFace: View {
    let head: Head
    var body: some View {
        let p = Feed.shared.place(head.id)
        let hs = p.map { Feed.shared.hours($0, max: 24) } ?? []
        GeometryReader { g in
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .firstTextBaseline) {
                    Text(head.title).font(.fig(17, .bold))
                    Spacer()
                    if let h = hs.first { Text("\(h.wind?.whole ?? "–") km/h, \(h.air?.whole ?? "–")°").font(.fig(14)) }
                }.padding(.horizontal, 16).padding(.top, 13).padding(.bottom, 6)
                if head.official != nil {
                    Text("Official advice is in place. Read it first.").font(.fig(13, .semibold)).foregroundStyle(
                        Level.veryHigh.ink(false)
                    ).padding(.horizontal, 16).padding(.bottom, 2)
                }
                if hs.isEmpty {
                    Text("The hourly weather has not arrived.").font(.fig(14)).padding(16)
                } else {
                    Waterline(
                        hours: hs, days: head.days, light: p?.hourly?.light ?? [], px: (g.size.width - 32) / 24,
                        up: head.official != nil ? 122 : 142, dn: 60, every: 6
                    ).padding(.horizontal, 16)
                }
                HStack {
                    ForEach(0..<min(2, head.days.count), id: \.self) { i in
                        Text(
                            "\(head.days[i].level.map { "\($0.word) risk" } ?? "No forecast") \(i == 0 ? "all today" : "all \(Feed.shared.name(head.days[i].date, long: true))")"
                        ).font(.fig(12.5, .semibold)).foregroundStyle(head.days[i].level?.ink(true) ?? .foamDim)
                        if i == 0 { Spacer() }
                    }
                }.padding(.horizontal, 16).padding(.top, 6)
                if let c = Feed.shared.copyLine {
                    Text(c).font(.fig(11.5)).foregroundStyle(Color.foamDim).padding(.horizontal, 16).padding(.top, 2)
                }
                Spacer(minLength: 0)
            }.foregroundStyle(Color(hex: 0x0c2a30))
        }.background {
            VStack(spacing: 0) {
                Color(hex: 0xedf4f3).frame(height: 182)
                Color.deep
            }
        }.environment(\.colorScheme, .light)
    }
}
struct LockRect: View {
    let head: Head
    var body: some View {
        VStack(alignment: .leading, spacing: 1) {
            Text(Feed.shared.savedCopy ? "\(head.title), saved copy" : head.title).font(.fig(13)).lineLimit(1)
            Text(head.phrase(0)).font(.fig(16, .bold)).lineLimit(1)
            Marks(days: head.days, height: 11, mono: true)
        }
    }
}
struct LockCircle: View {
    let head: Head
    var body: some View {
        VStack(spacing: -2) {
            Text(head.water.map { "\($0.c.whole)°" } ?? "–").font(.fig(20, .bold))
            Text("water").font(.fig(11))
        }
    }
}
