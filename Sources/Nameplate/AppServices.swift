import AppKit
import Combine
import NameplateCore
import notify

/// Long-lived controllers, wired together once at launch. App-lifetime object:
/// observers are registered once and never removed.
@MainActor
final class AppServices {
    private let settings: AppSettings
    private var overlay: OverlayController?
    private var splash: SplashController?
    private var attention: AttentionController?
    private var configImport: ConfigImportController?
    private var monitor: ConnectionMonitor?
    private var statusItem: StatusItemController?
    private var settingsWindow: SettingsWindowController?
    private(set) var updater: UpdaterController?
    private let remoteMonitor = RemoteViewMonitor()
    private let infoLineProvider = InfoLineProvider()
    private var settingsCancellable: AnyCancellable?
    private var pendingAttentionRequests: [AttentionRequest] = []
    private var attentionShowing = false
    private var activeAttentionRequest: AttentionRequest?
    private var latestAttentionDismissalCutoff: Date?

    init(settings: AppSettings) {
        self.settings = settings
    }

    func showSplash(force: Bool = false) {
        self.splash?.show(force: force)
    }

    func showSettings(tab: SettingsTab? = nil) {
        if self.settingsWindow == nil {
            self.settingsWindow = SettingsWindowController(
                settings: self.settings,
                services: self,
                infoLineProvider: self.infoLineProvider)
        }
        self.settingsWindow?.show(tab: tab)
    }

    func showConfig(_ proposal: ConfigProposal) {
        if self.configImport == nil {
            self.configImport = ConfigImportController(settings: self.settings, services: self)
        }
        self.configImport?.show(proposal)
    }

    var hasActiveAttention: Bool {
        self.attentionShowing || !self.pendingAttentionRequests.isEmpty
            || (self.attention?.isActive ?? false)
    }

    func dismissAttention(upTo cutoff: Date) {
        let effectiveCutoff = max(self.latestAttentionDismissalCutoff ?? cutoff, cutoff)
        self.latestAttentionDismissalCutoff = effectiveCutoff
        self.collectAttentionRequests()
        guard !(self.activeAttentionRequest?.wasCreated(after: effectiveCutoff) ?? false) else { return }
        self.attentionShowing = false
        self.activeAttentionRequest = nil
        self.attention?.dismissActive()
    }

    func start() {
        guard self.monitor == nil else { return }
        let settings = self.settings
        self.infoLineProvider.configure(
            fields: settings.tagInfoFields,
            location: settings.identity.location)
        self.overlay = OverlayController(
            settings: settings,
            remoteMonitor: self.remoteMonitor,
            infoLineProvider: self.infoLineProvider)
        self.splash = SplashController(settings: settings)
        self.attention = AttentionController(settings: settings)
        self.statusItem = StatusItemController(settings: settings, services: self)
        self.updater = UpdaterController(settings: settings)
        let monitor = ConnectionMonitor()
        self.monitor = monitor

        self.remoteMonitor.onChange = { [weak self] in
            self?.overlay?.applyVisibility()
        }
        self.remoteMonitor.setPollingEnabled(settings.visibilityMode == .remoteOnly)
        self.settingsCancellable = settings.objectWillChange
            .receive(on: DispatchQueue.main)
            .sink { [weak self] _ in
                DispatchQueue.main.async {
                    guard let self else { return }
                    self.remoteMonitor.setPollingEnabled(self.settings.visibilityMode == .remoteOnly)
                    self.infoLineProvider.configure(
                        fields: self.settings.tagInfoFields,
                        location: self.settings.identity.location)
                }
            }

        self.splash?.screenFilter = { [weak self] screen in
            guard let self else { return true }
            return self.remoteMonitor.allowsDecoration(on: screen, mode: self.settings.visibilityMode)
        }

        monitor.onTrigger = { [weak self, weak settings] trigger in
            guard let self, let settings else { return }
            let wanted = switch trigger {
            case .wake: settings.splashOnWake
            case .unlock: settings.splashOnUnlock
            case .displayChange: settings.splashOnDisplayChange
            }
            if wanted {
                self.splash?.show()
            }
        }

        // Scripting hooks that work everywhere, no app activation needed:
        //   notifyutil -p com.steipete.nameplate.splash
        self.registerDarwinTrigger(name: "com.steipete.nameplate.splash") { services in
            services.splash?.show(force: true)
        }
        self.registerDarwinTrigger(name: "com.steipete.nameplate.settings") { services in
            services.showSettings()
        }
        self.registerDarwinTrigger(name: AttentionRequest.notificationName) { services in
            services.drainAttentionRequests()
        }
        self.registerDarwinTrigger(name: "com.steipete.nameplate.attention.dismiss") { services in
            services.dismissAttention(upTo: Date())
        }
        self.registerDarwinTrigger(name: AttentionDismissal.notificationName) { services in
            let cutoff = AttentionDismissal.read()?.createdAt ?? Date()
            services.dismissAttention(upTo: cutoff)
        }

        // Darwin notifications are not queued: a CLI-triggered cold launch can
        // post before our observer exists. Pick up anything already on disk.
        self.latestAttentionDismissalCutoff = AttentionDismissal.read()?.createdAt
        self.drainAttentionRequests()
    }

    private func drainAttentionRequests() {
        self.collectAttentionRequests()
        self.showNextAttentionRequest()
    }

    private func collectAttentionRequests() {
        let drained = AttentionRequest.drainAll()
        self.pendingAttentionRequests.append(contentsOf: drained.pending)
        guard let cutoff = self.latestAttentionDismissalCutoff else {
            self.acknowledge(drained.expired, outcome: .expired)
            return
        }
        let pending = Self.partitionByDismissal(self.pendingAttentionRequests, cutoff: cutoff)
        let expired = Self.partitionByDismissal(drained.expired, cutoff: cutoff)
        self.pendingAttentionRequests = pending.after
        self.acknowledge(pending.dismissed + expired.dismissed, outcome: .autoDismissed)
        self.acknowledge(expired.after, outcome: .expired)
    }

    static func partitionByDismissal(
        _ requests: [AttentionRequest],
        cutoff: Date) -> (after: [AttentionRequest], dismissed: [AttentionRequest])
    {
        var after: [AttentionRequest] = []
        var dismissed: [AttentionRequest] = []
        for request in requests {
            if request.wasCreated(after: cutoff) {
                after.append(request)
            } else {
                dismissed.append(request)
            }
        }
        return (after, dismissed)
    }

    private func showNextAttentionRequest() {
        guard !self.attentionShowing else { return }
        let selection = Self.takeNextFreshAttentionRequest(from: &self.pendingAttentionRequests)
        self.acknowledge(selection.expired, outcome: .expired)
        guard let request = selection.request else { return }
        self.attentionShowing = true
        self.activeAttentionRequest = request
        self.attention?.show(request) { [weak self] in
            guard let self else { return }
            self.attentionShowing = false
            self.activeAttentionRequest = nil
            self.showNextAttentionRequest()
        }
    }

    static func takeNextFreshAttentionRequest(
        from requests: inout [AttentionRequest],
        now: Date = Date()) -> (request: AttentionRequest?, expired: [AttentionRequest])
    {
        var expired: [AttentionRequest] = []
        while !requests.isEmpty {
            let request = requests.removeFirst()
            if request.isFresh(at: now) {
                return (request, expired)
            }
            expired.append(request)
        }
        return (nil, expired)
    }

    private func acknowledge(_ requests: [AttentionRequest], outcome: AttentionAck.Outcome) {
        var wroteAcknowledgment = false
        for request in requests {
            guard let id = request.id else { continue }
            do {
                try AttentionAck(id: id, outcome: outcome).write()
                wroteAcknowledgment = true
            } catch {
                NSLog("Nameplate: writing attention acknowledgment failed: \(error)")
            }
        }
        if wroteAcknowledgment {
            notify_post(AttentionAck.notificationName)
        }
    }

    private func registerDarwinTrigger(name: String, action: @escaping @MainActor (AppServices) -> Void) {
        var token: Int32 = 0
        notify_register_dispatch(name, &token, DispatchQueue.main) { [weak self] (_: Int32) in
            MainActor.assumeIsolated {
                guard let self else { return }
                action(self)
            }
        }
    }
}
