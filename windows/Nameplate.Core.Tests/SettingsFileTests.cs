using Nameplate.Core;
using Xunit;

namespace Nameplate.Core.Tests;

public sealed class SettingsFileTests
{
    [Fact]
    public void RealFileReloadPreservesInvalidOrUnreadableSettingsButResetsMissingFiles()
    {
        var directory = Path.Combine(Path.GetTempPath(), "nameplate-settings-" + Guid.NewGuid());
        Directory.CreateDirectory(directory);
        var path = Path.Combine(directory, "settings.json");
        var previous = new LocalSettings { Name = "Kept", Layers = new() { TagEnabled = false } };
        try
        {
            File.WriteAllText(path, "{");
            Assert.Same(previous, SettingsFile.Load(path, previous));
            File.WriteAllText(path, "null");
            Assert.Same(previous, SettingsFile.Load(path, previous));
            Assert.Same(previous, SettingsFile.Load(directory, previous));
            File.WriteAllText(path, "{\"name\":\"New\"}");
            Assert.Equal("New", SettingsFile.Load(path, previous).Name);
            File.Delete(path);
            Assert.Null(SettingsFile.Load(path, previous).Name);
        }
        finally { Directory.Delete(directory, true); }
    }
}
