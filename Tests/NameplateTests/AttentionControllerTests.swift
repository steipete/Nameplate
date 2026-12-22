import AppKit
import NameplateCore
import SwiftUI
import Testing
@testable import Nameplate

@MainActor
@Suite("Attention card presentation")
struct AttentionControllerTests {
    @Test func constrainedMeasurementDoesNotCreateFullHeightInputPanel() {
        let controller = NSHostingController(
            rootView: AttentionCardView(
                request: AttentionRequest(
                    title: "Codex to Nameplate",
                    message: "Issue 22 regression"),
                colorHex: "#1D9E75",
                identity: MacIdentity(name: "miniclaw", colorHex: "#1D9E75")))
        let available = NSSize(width: AttentionController.cardMaximumWidth, height: 680)

        let size = controller.sizeThatFits(in: available)

        #expect(AttentionController.isValidCardSize(size, fitting: available))
        #expect(size.height < 250)
    }

    @Test func rejectsInvalidOrOversizedCardMeasurements() {
        let available = NSSize(width: 584, height: 680)
        #expect(!AttentionController.isValidCardSize(.zero, fitting: available))
        #expect(!AttentionController.isValidCardSize(
            NSSize(width: 584, height: 681),
            fitting: available))
        #expect(!AttentionController.isValidCardSize(
            NSSize(width: CGFloat.infinity, height: 100),
            fitting: available))
    }

    @Test func longMessagesStayWithinTheCardHeightLimit() {
        let controller = NSHostingController(
            rootView: AttentionCardView(
                request: AttentionRequest(
                    title: "Long attention request",
                    message: String(repeating: "This message must not create a full-screen input panel. ", count: 100)),
                colorHex: "#1D9E75",
                identity: MacIdentity(name: "miniclaw", colorHex: "#1D9E75")))
        let available = NSSize(
            width: AttentionController.cardMaximumWidth,
            height: AttentionController.cardMaximumHeight)

        let size = controller.sizeThatFits(in: available)

        #expect(AttentionController.isValidCardSize(size, fitting: available))
        #expect(size.height <= AttentionController.cardMaximumHeight)
    }

    @Test func floatingPanelsRetainTheirRequestedOverlayLevel() throws {
        let screen = try #require(NSScreen.main ?? NSScreen.screens.first)
        for level in [NSWindow.Level.statusBar, NSWindow.Level(rawValue: NSWindow.Level.statusBar.rawValue + 1)] {
            let panel = OverlayPanelFactory.makePanel(for: screen, level: level)
            defer { panel.close() }
            #expect(panel.isFloatingPanel)
            #expect(panel.level == level)
            #expect(panel.ignoresMouseEvents)
        }
    }

    @Test func interactivePanelStartsClickThroughAndAvoidsStationaryBehavior() throws {
        let screen = try #require(NSScreen.main ?? NSScreen.screens.first)
        let panel = OverlayPanelFactory.makeAttentionCardPanel(for: screen, level: .floating)
        defer { panel.close() }

        #expect(panel.ignoresMouseEvents)
        #expect(panel.collectionBehavior.contains(.canJoinAllSpaces))
        #expect(!panel.collectionBehavior.contains(.stationary))
    }

    @Test func activeBordersFollowDisplayCountWithoutReplacingTheAlert() throws {
        let screen = try #require(NSScreen.main ?? NSScreen.screens.first)
        let controller = AttentionController(settings: AppSettings())
        var completions = 0
        controller.show(AttentionRequest(message: "Display changes", color: "#17B")) {
            completions += 1
        }
        defer { controller.dismissActive() }

        controller.syncFrames(validatePresentation: false, screens: [screen])
        let original = try #require(controller.borderPanels.first)
        controller.syncFrames(validatePresentation: false, screens: [screen, screen])
        #expect(controller.borderPanels.count == 2)
        let added = try #require(controller.borderPanels.last)
        #expect(added !== original)
        #expect(added.isVisible && added.ignoresMouseEvents)
        #expect(added.level == original.level)
        let border = try #require(added.contentView as? NSHostingView<PulsatingBorderView>)
        #expect(border.rootView.colorHex == "#1177BB")

        controller.syncFrames(validatePresentation: false, screens: [screen, screen])
        #expect(controller.borderPanels == [original, added])
        controller.syncFrames(validatePresentation: false, screens: [screen])
        #expect(controller.borderPanels == [original])
        #expect(!added.isVisible)
        controller.syncFrames(validatePresentation: false, screens: [])
        #expect(controller.borderPanels.isEmpty)
        #expect(controller.isActive && controller.isMonitoringClicks)
        controller.syncFrames(validatePresentation: false, screens: [screen])
        #expect(controller.borderPanels.count == 1)
        #expect(completions == 0)
        controller.dismissActive()
        #expect(completions == 1)
        controller.syncFrames(validatePresentation: false, screens: [screen])
        #expect(controller.borderPanels.isEmpty)
    }

    @Test func settledLossOfAllDisplaysStillFinishesTheCard() {
        let controller = AttentionController(settings: AppSettings())
        var completions = 0
        controller.show(AttentionRequest(message: "Disconnect")) { completions += 1 }
        defer { controller.dismissActive() }

        controller.syncFrames(validatePresentation: false, screens: [])
        #expect(controller.isActive)
        controller.syncFrames(validatePresentation: true, screens: [])
        #expect(!controller.isActive)
        #expect(!controller.isMonitoringClicks)
        #expect(completions == 1)
    }

    @Test func explicitDismissCompletesPresentedRequestExactlyOnce() {
        let controller = AttentionController(settings: AppSettings())
        var completionCount = 0
        controller.show(AttentionRequest(title: "Queue proof", message: "First")) {
            completionCount += 1
        }

        #expect(controller.isActive)
        controller.dismissActive()
        #expect(!controller.isActive)
        #expect(completionCount == 1)

        controller.dismissActive()
        #expect(completionCount == 1)
    }

    @Test func userClickDismissesWithoutMakingTheCardInteractive() {
        let controller = AttentionController(settings: AppSettings())
        let id = "test-click-dismiss-\(UUID().uuidString)"
        defer {
            controller.dismissActive()
            AttentionAck.remove(matching: id)
        }

        controller.show(AttentionRequest(id: id, message: "needs a human"))

        #expect(controller.isActive)
        #expect(controller.isMonitoringClicks)
        #expect(controller.cardIsClickThrough)

        controller.dismissFromUserClick()

        #expect(!controller.isMonitoringClicks)
        #expect(controller.cardIsClickThrough)
        #expect(AttentionAck.consume(matching: id)?.outcome == .clicked)
    }

    @Test func localClickForwarderReturnsTheOriginalEvent() throws {
        let event = try #require(NSEvent.mouseEvent(
            with: .leftMouseDown,
            location: .zero,
            modifierFlags: [],
            timestamp: 0,
            windowNumber: 0,
            context: nil,
            eventNumber: 1,
            clickCount: 1,
            pressure: 1))
        var clickCount = 0

        let forwarded = AttentionController.forwardClick(event) {
            clickCount += 1
        }

        #expect(forwarded === event)
        #expect(clickCount == 1)
    }

    @Test func queuedPresentationSkipsRequestsThatExpiredWhileWaiting() throws {
        let now = Date(timeIntervalSince1970: 1_800_000_000)
        var requests = [
            AttentionRequest(
                message: "stale past",
                createdAt: now.addingTimeInterval(-AttentionRequest.maxAge - 1)),
            AttentionRequest(
                message: "stale future",
                createdAt: now.addingTimeInterval(AttentionRequest.maxAge + 1)),
            AttentionRequest(message: "fresh", createdAt: now),
        ]

        let selection = AppServices.takeNextFreshAttentionRequest(from: &requests, now: now)
        let next = try #require(selection.request)

        #expect(next.message == "fresh")
        #expect(selection.expired.map(\.message) == ["stale past", "stale future"])
        #expect(requests.isEmpty)
    }

    @Test func laterDrainStillRejectsRequestsCreatedBeforeDismissal() {
        let cutoff = Date(timeIntervalSince1970: 1_800_000_000)
        let requests = [
            AttentionRequest(message: "before", createdAt: cutoff.addingTimeInterval(-1)),
            AttentionRequest(message: "undated"),
            AttentionRequest(message: "after", createdAt: cutoff.addingTimeInterval(1)),
        ]

        let result = AppServices.partitionByDismissal(requests, cutoff: cutoff)

        #expect(result.after.map(\.message) == ["after"])
        #expect(result.dismissed.map(\.message) == ["before", "undated"])
    }

    // A forced teardown (the `nameplate dismiss` recovery command, or any
    // fail-safe path that can't keep the card presented) must complete a
    // waiting `--wait` CLI instead of leaving it blocked until timeout.
    @Test func forcedDismissAcknowledgesTheWaitingRequest() {
        let controller = AttentionController(settings: AppSettings())
        let id = "test-forced-dismiss-\(UUID().uuidString)"
        defer { AttentionAck.remove(matching: id) }

        // No duration = sticky: the card would otherwise stay up until clicked.
        controller.show(AttentionRequest(id: id, message: "needs a human"))
        controller.dismissActive()

        let ack = AttentionAck.consume(matching: id)
        #expect(ack?.outcome == .autoDismissed)
    }
}
