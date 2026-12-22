/// How many existing attention-border panels to keep, close, or open
/// when the connected display count changes.
package struct AttentionBorderPlan: Equatable, Sendable {
    package let keepCount: Int
    package let closeCount: Int
    package let openCount: Int
}

package enum AttentionBorderSync {
    package static func plan(panelCount: Int, screenCount: Int) -> AttentionBorderPlan {
        let keepCount = min(max(panelCount, 0), max(screenCount, 0))
        return AttentionBorderPlan(
            keepCount: keepCount,
            closeCount: max(panelCount - keepCount, 0),
            openCount: max(screenCount - keepCount, 0))
    }
}
