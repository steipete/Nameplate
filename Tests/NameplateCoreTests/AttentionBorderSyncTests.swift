import Testing
@testable import NameplateCore

@Suite("AttentionBorderSync")
struct AttentionBorderSyncTests {
    @Test func onePanelAndTwoScreensOpensOnePanel() {
        let plan = AttentionBorderSync.plan(panelCount: 1, screenCount: 2)
        #expect(plan.keepCount == 1)
        #expect(plan.closeCount == 0)
        #expect(plan.openCount == 1)
    }

    @Test func twoPanelsAndOneScreenClosesTheExtraPanel() {
        let plan = AttentionBorderSync.plan(panelCount: 2, screenCount: 1)
        #expect(plan.keepCount == 1)
        #expect(plan.closeCount == 1)
        #expect(plan.openCount == 0)
    }

    @Test func twoPanelsAndTwoScreensKeepsBoth() {
        let plan = AttentionBorderSync.plan(panelCount: 2, screenCount: 2)
        #expect(plan.keepCount == 2)
        #expect(plan.closeCount == 0)
        #expect(plan.openCount == 0)
    }
}
