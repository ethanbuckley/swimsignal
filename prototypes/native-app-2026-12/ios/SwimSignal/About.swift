import SwiftUI

/// What the app is, what it keeps, and where to read the rest.
struct About: View {
    @Environment(\.dismiss) private var dismiss
    private static let site = "https://swimsignal.co.uk/"
    private var version: String { Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "" }
    var body: some View {
        NavigationStack {
            List {
                Section("Before you rely on it") {
                    Text(
                        "SwimSignal forecasts the risk of pollution. It is not a test of the water and it does not tell you that a swim is safe. Check warning signs and official advice at the water. In an emergency call 999."
                    )
                }
                Section("What the app keeps") {
                    Text(
                        "Your saved waters, watched swims and journal stay on this phone. The app fetches forecast files from swimsignal.co.uk."
                    )
                }
                Section {
                    Link("Privacy policy", destination: URL(string: Self.site + "privacy.html")!)
                    Link("Terms", destination: URL(string: Self.site + "terms.html")!)
                    Link("About and data sources", destination: URL(string: Self.site + "about.html")!)
                }
                Section { Text("Version \(version)").foregroundStyle(Color.dim) }
            }
            .navigationTitle("About").navigationBarTitleDisplayMode(.inline).toolbar {
                ToolbarItem(placement: .confirmationAction) { Button("Done") { dismiss() } }
            }
        }
    }
}
