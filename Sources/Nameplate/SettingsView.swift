enum SettingsTab: String, Hashable, CaseIterable {
    case identity, layers, splash, general, about

    var label: String {
        switch self {
        case .identity: "Identity"
        case .layers: "Layers"
        case .splash: "Splash"
        case .general: "General"
        case .about: "About"
        }
    }
}
