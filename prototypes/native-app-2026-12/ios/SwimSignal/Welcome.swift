import SwiftUI

/// The first opening: what the forecast is and is not, and which waters are the person's own.
struct Welcome: View {
    let done: () -> Void
    @Environment(Store.self) private var store
    @State private var query = ""
    private var places: [Head] {
        let all = Feed.shared.index.places.sorted { $0.title < $1.title }
        return query.isEmpty
            ? all
            : all.filter { "\($0.title) \($0.sub ?? "") \($0.area ?? "")".localizedCaseInsensitiveContains(query) }
    }
    var body: some View {
        NavigationStack {
            List {
                Section {
                    Text(
                        "SwimSignal forecasts the risk of pollution at places people swim. It is a forecast, not a test of the water. It can be wrong, and it does not tell you that a swim is safe."
                    )
                    Text("Check warning signs and official advice at the water, and judge the conditions yourself.")
                }
                Section("Choose your waters") {
                    ForEach(places) { p in
                        Button {
                            store.toggle(p.id)
                        } label: {
                            HStack {
                                VStack(alignment: .leading) {
                                    Text(p.title).foregroundStyle(Color.ink)
                                    Text(p.sub ?? p.area ?? "").font(.fig(13)).foregroundStyle(Color.dim)
                                }
                                Spacer()
                                Image(systemName: store.saved.contains(p.id) ? "bookmark.fill" : "bookmark")
                            }.frame(minHeight: 44)
                        }.accessibilityAddTraits(store.saved.contains(p.id) ? .isSelected : [])
                    }
                }
            }
            .searchable(text: $query, placement: .navigationBarDrawer(displayMode: .always), prompt: "River, lake or beach")
            .navigationTitle("Welcome").toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done", action: done) }
            }
        }
    }
}
