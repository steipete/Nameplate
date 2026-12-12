using Nameplate.App;
using Xunit;

namespace Nameplate.App.Tests;

public sealed class AttentionRebuildTests
{
    [Fact]
    public void SettingsRefreshKeepsEveryAttentionWindow()
    {
        var windows = new List<string> { "primary", "secondary" };
        var closed = new List<string>();

        AttentionRebuild.Apply(
            screensChanged: false,
            windows,
            new[] { "screen-a", "screen-b" },
            (_, _) => { },
            closed.Add);

        Assert.Equal(new[] { "primary", "secondary" }, windows);
        Assert.Empty(closed);
    }

    [Fact]
    public void ScreenChangeKeepsOverlappingWindowsAndDropsExtras()
    {
        var windows = new List<string> { "primary", "secondary" };
        var placed = new List<(string Window, string Screen)>();
        var closed = new List<string>();

        AttentionRebuild.Apply(
            screensChanged: true,
            windows,
            new[] { "only" },
            (window, screen) => placed.Add((window, screen)),
            closed.Add);

        Assert.Equal(new[] { "primary" }, windows);
        Assert.Equal(new[] { ("primary", "only") }, placed);
        Assert.Equal(new[] { "secondary" }, closed);
    }

    [Fact]
    public void ScreenChangeRepositionsEveryWindowWhenTheCountMatches()
    {
        var windows = new List<string> { "primary", "secondary" };
        var placed = new List<(string Window, string Screen)>();
        var closed = new List<string>();

        AttentionRebuild.Apply(
            screensChanged: true,
            windows,
            new[] { "moved-a", "moved-b" },
            (window, screen) => placed.Add((window, screen)),
            closed.Add);

        Assert.Equal(new[] { "primary", "secondary" }, windows);
        Assert.Equal(new[] { ("primary", "moved-a"), ("secondary", "moved-b") }, placed);
        Assert.Empty(closed);
    }
    [Fact]
    public void NewDisplaysReceiveTheActiveAttentionRequest()
    {
        var windows = new List<string> { "original" };
        AttentionRebuild.Apply(true, windows, new[] { "first", "second" },
            (_, _) => { }, _ => { }, screen => "created-" + screen);
        Assert.Equal(new[] { "original", "created-second" }, windows);
    }
}
