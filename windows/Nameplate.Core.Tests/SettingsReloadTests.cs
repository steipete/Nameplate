using Nameplate.Core;
using Xunit;

namespace Nameplate.Core.Tests;

public sealed class SettingsReloadTests
{
    [Fact]
    public void UnreadableFileKeepsTheRunningSettings()
    {
        var previous = new LocalSettings { Name = "Kept" };

        var chosen = SettingsReload.Choose(null, unreadable: true, previous);

        Assert.Equal("Kept", chosen.Name);
    }

    [Fact]
    public void MalformedJsonKeepsTheRunningSettings()
    {
        var previous = new LocalSettings { Name = "Kept" };

        var chosen = SettingsReload.Choose("{", unreadable: false, previous);

        Assert.Equal("Kept", chosen.Name);
    }

    [Fact]
    public void MissingFileUsesDefaults()
    {
        var previous = new LocalSettings { Name = "Kept" };

        var chosen = SettingsReload.Choose(null, unreadable: false, previous);

        Assert.Null(chosen.Name);
    }

    [Fact]
    public void ValidJsonReplacesTheRunningSettings()
    {
        var previous = new LocalSettings { Name = "Kept" };

        var chosen = SettingsReload.Choose("{\"name\":\"New\"}", unreadable: false, previous);

        Assert.Equal("New", chosen.Name);
    }
}
