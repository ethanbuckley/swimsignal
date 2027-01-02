import SwiftUI

/// Shows every face at its real size, because a script cannot place a widget on the simulator's Home Screen.
struct Gallery: View {
    @Environment(Store.self) private var store
    var body: some View {
        let h = store.heads
        ScrollView {
            VStack(spacing: 18) {
                HStack(spacing: 18) {
                    if let n = store.ahead.first {
                        NextFace(swim: n).frame(width: 164, height: 164).clipShape(.rect(cornerRadius: 24))
                    }
                    ForEach(h.dropFirst().prefix(1)) {
                        SmallFace(head: $0).frame(width: 164, height: 164).clipShape(.rect(cornerRadius: 24))
                    }
                }
                if let f = h.first {
                    LineFace(head: f).frame(width: 346, height: 272).clipShape(.rect(cornerRadius: 24))
                    TableFace(heads: h).frame(width: 346, height: 164).clipShape(.rect(cornerRadius: 24))
                    HStack(spacing: 20) {
                        LockRect(head: f).frame(width: 160, height: 72)
                        LockCircle(head: f).frame(width: 72, height: 72).background(.white.opacity(0.2), in: Circle())
                    }.foregroundStyle(.white)
                }
            }.padding(.top, 24).frame(maxWidth: .infinity)
        }.background(
            LinearGradient(colors: [Color(hex: 0x3f7f87), .deeper], startPoint: .top, endPoint: .bottom)
                .ignoresSafeArea()
        ).environment(\.colorScheme, .dark)
    }
}
