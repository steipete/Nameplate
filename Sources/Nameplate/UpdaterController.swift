import AppKit
import Security
import Sparkle

@MainActor
final class UpdaterController {
    private let controller: SPUStandardUpdaterController?
    let unavailableReason: String?

    init(settings: AppSettings) {
        let bundleURL = Bundle.main.bundleURL
        if bundleURL.pathExtension == "app", InstallOrigin.isHomebrewCask(appBundleURL: bundleURL) {
            self.unavailableReason = "Updates managed by Homebrew. Run: brew upgrade --cask nameplate"
            self.controller = nil
        } else if bundleURL.pathExtension == "app", isDeveloperIDSigned(bundleURL: bundleURL) {
            self.unavailableReason = nil
            self.controller = SPUStandardUpdaterController(
                startingUpdater: false, updaterDelegate: nil, userDriverDelegate: nil)
            self.setAutomaticUpdates(settings.autoUpdateEnabled)
            self.controller?.startUpdater()
        } else {
            self.unavailableReason = "Updates unavailable in this build."
            self.controller = nil
        }
    }

    func setAutomaticUpdates(_ enabled: Bool) {
        self.controller?.updater.automaticallyChecksForUpdates = enabled
        self.controller?.updater.automaticallyDownloadsUpdates = enabled
    }

    func checkForUpdates() {
        self.controller?.checkForUpdates(nil)
    }
}

private func isDeveloperIDSigned(bundleURL: URL) -> Bool {
    var staticCode: SecStaticCode?
    guard SecStaticCodeCreateWithPath(bundleURL as CFURL, SecCSFlags(), &staticCode) == errSecSuccess,
          let code = staticCode else { return false }

    var infoCF: CFDictionary?
    guard SecCodeCopySigningInformation(code, SecCSFlags(rawValue: kSecCSSigningInformation), &infoCF) == errSecSuccess,
          let info = infoCF as? [String: Any],
          let certs = info[kSecCodeInfoCertificates as String] as? [SecCertificate],
          let leaf = certs.first else { return false }

    if let summary = SecCertificateCopySubjectSummary(leaf) as String? {
        return summary.hasPrefix("Developer ID Application:")
    }
    return false
}
