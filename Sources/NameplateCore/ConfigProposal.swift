import Foundation

/// Settings proposed by a `nameplate://config` link. Every field remains
/// optional so links can update only the values they carry.
public struct ConfigProposal: Equatable, Sendable {
    public var name: String?
    public var glyph: String?
    public var colorHex: String?
    public var frameThickness: Double?
    public var frameOpacity: Double?
    public var cornerRadius: Double?
    public var roundTopLeft: Bool?
    public var roundTopRight: Bool?
    public var roundBottomLeft: Bool?
    public var roundBottomRight: Bool?
    public var tagCorner: TagPosition?
    public var tagHorizontalOffset: Double?
    public var tagVerticalOffset: Double?
    public var watermarkOpacity: Double?
    public var frameEnabled: Bool?
    public var tagEnabled: Bool?
    public var watermarkEnabled: Bool?
    public var splashDuration: Double?

    public init?(url: URL) {
        guard url.scheme?.lowercased() == "nameplate", url.host()?.lowercased() == "config",
              let components = URLComponents(url: url, resolvingAgainstBaseURL: false)
        else { return nil }

        var recognizedParameter = false
        for item in components.queryItems ?? [] {
            guard let value = item.value else { continue }
            switch item.name {
            case "name":
                let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
                self.name = String(trimmed.prefix(64))
            case "glyph":
                self.glyph = String(value.prefix(4))
            case "color":
                self.colorHex = ColorHex.normalize(value)
            case "frameThickness":
                self.frameThickness = Self.number(value, clampedTo: 1...20)
            case "frameOpacity":
                self.frameOpacity = Self.number(value, clampedTo: 0.1...1)
            case "cornerRadius":
                self.cornerRadius = Self.number(value, clampedTo: 0...60)
            case "roundTopLeft":
                self.roundTopLeft = Self.boolean(value)
            case "roundTopRight":
                self.roundTopRight = Self.boolean(value)
            case "roundBottomLeft":
                self.roundBottomLeft = Self.boolean(value)
            case "roundBottomRight":
                self.roundBottomRight = Self.boolean(value)
            case "tagCorner":
                self.tagCorner = TagPosition(rawValue: value)
            case "tagHorizontalOffset":
                self.tagHorizontalOffset = Self.finiteNumber(value)
            case "tagVerticalOffset":
                self.tagVerticalOffset = Self.finiteNumber(value)
            case "watermarkOpacity":
                self.watermarkOpacity = Self.number(value, clampedTo: 0...0.5)
            case "frameEnabled":
                self.frameEnabled = Self.boolean(value)
            case "tagEnabled":
                self.tagEnabled = Self.boolean(value)
            case "watermarkEnabled":
                self.watermarkEnabled = Self.boolean(value)
            case "splashDuration":
                self.splashDuration = Self.number(value, clampedTo: 0.5...10)
            default:
                continue
            }
            recognizedParameter = true
        }
        guard recognizedParameter else { return nil }
    }

    public var isEmpty: Bool {
        self.name == nil && self.glyph == nil && self.colorHex == nil
            && self.frameThickness == nil && self.frameOpacity == nil && self.cornerRadius == nil
            && self.roundTopLeft == nil && self.roundTopRight == nil
            && self.roundBottomLeft == nil && self.roundBottomRight == nil
            && self.tagCorner == nil && self.tagHorizontalOffset == nil && self.tagVerticalOffset == nil
            && self.watermarkOpacity == nil
            && self.frameEnabled == nil && self.tagEnabled == nil && self.watermarkEnabled == nil
            && self.splashDuration == nil
    }

    public var summaryItems: [(label: String, value: String)] {
        var items: [(label: String, value: String)] = []
        if let name { items.append(("Name", name)) }
        if let glyph { items.append(("Glyph", glyph)) }
        if let colorHex { items.append(("Color", colorHex)) }
        if let frameThickness {
            items.append(("Frame thickness", Self.numberSummary(frameThickness)))
        }
        if let frameOpacity { items.append(("Frame opacity", Self.numberSummary(frameOpacity))) }
        if let cornerRadius { items.append(("Corner radius", Self.numberSummary(cornerRadius))) }
        if let roundTopLeft { items.append(("Round top left", Self.booleanSummary(roundTopLeft))) }
        if let roundTopRight { items.append(("Round top right", Self.booleanSummary(roundTopRight))) }
        if let roundBottomLeft {
            items.append(("Round bottom left", Self.booleanSummary(roundBottomLeft)))
        }
        if let roundBottomRight {
            items.append(("Round bottom right", Self.booleanSummary(roundBottomRight)))
        }
        if let tagCorner { items.append(("Tag position", tagCorner.label)) }
        if let tagHorizontalOffset {
            items.append(("Tag horizontal offset", Self.numberSummary(tagHorizontalOffset)))
        }
        if let tagVerticalOffset {
            items.append(("Tag vertical offset", Self.numberSummary(tagVerticalOffset)))
        }
        if let watermarkOpacity {
            items.append(("Watermark opacity", Self.numberSummary(watermarkOpacity)))
        }
        if let frameEnabled { items.append(("Frame enabled", Self.booleanSummary(frameEnabled))) }
        if let tagEnabled { items.append(("Tag enabled", Self.booleanSummary(tagEnabled))) }
        if let watermarkEnabled {
            items.append(("Watermark enabled", Self.booleanSummary(watermarkEnabled)))
        }
        if let splashDuration {
            items.append(("Splash duration", Self.numberSummary(splashDuration)))
        }
        return items
    }

    private static func finiteNumber(_ text: String) -> Double? {
        guard let value = Double(text), value.isFinite else { return nil }
        return value
    }

    private static func number(_ text: String, clampedTo range: ClosedRange<Double>) -> Double? {
        guard let value = self.finiteNumber(text) else { return nil }
        return min(max(value, range.lowerBound), range.upperBound)
    }

    private static func boolean(_ text: String) -> Bool? {
        switch text.trimmingCharacters(in: .whitespacesAndNewlines).lowercased() {
        case "1", "true", "yes": true
        case "0", "false", "no": false
        default: nil
        }
    }

    private static func numberSummary(_ value: Double) -> String {
        value.formatted(.number.precision(.fractionLength(0...2)))
    }

    private static func booleanSummary(_ value: Bool) -> String {
        value ? "Yes" : "No"
    }
}
