namespace Nameplate.App;

internal static class AttentionHookFallback
{
    public static bool CardMustAcceptClicks(bool hookInstalled, bool hasDuration) =>
        !hookInstalled && !hasDuration;
}
