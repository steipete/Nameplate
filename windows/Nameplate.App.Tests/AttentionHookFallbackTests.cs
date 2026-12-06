using Nameplate.App;
using Xunit;

namespace Nameplate.App.Tests;

public sealed class AttentionHookFallbackTests
{
    [Theory]
    [InlineData(false, false, true)]
    [InlineData(true, false, false)]
    [InlineData(false, true, false)]
    [InlineData(true, true, false)]
    public void StickyCardAcceptsClicksOnlyWhenTheHookIsMissing(bool hookInstalled, bool hasDuration, bool acceptClicks)
    {
        Assert.Equal(acceptClicks, AttentionHookFallback.CardMustAcceptClicks(hookInstalled, hasDuration));
    }
}
