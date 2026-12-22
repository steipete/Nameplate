/// How many existing attention-border panels to keep, close, or open
/// when the connected display count changes.
public struct AttentionBorderPlan: Equatable, Sendable {
    public var keepCount: Int
    public var closeCount: Int
    public var openCount: Int

    public init(keepCount: Int, closeCount: Int, openCount: Int) {
        self.keepCount = keepCount
        self.closeCount = closeCount
        self.openCount = openCount
    }
}

public enum AttentionBorderSync {
    public static func plan(panelCount: Int, screenCount: Int) -> AttentionBorderPlan {
        let keepCount = min(max(panelCount, 0), max(screenCount, 0))
        return AttentionBorderPlan(
            keepCount: keepCount,
            closeCount: max(panelCount - keepCount, 0),
            openCount: max(screenCount - keepCount, 0))
    }
}
