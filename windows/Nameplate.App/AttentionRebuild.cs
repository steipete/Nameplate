namespace Nameplate.App;

internal static class AttentionRebuild
{
    public static void Apply<TWindow, TScreen>(
        bool screensChanged,
        List<TWindow> windows,
        IReadOnlyList<TScreen> screens,
        Action<TWindow, TScreen> place,
        Action<TWindow> closeDropped)
    {
        if (!screensChanged)
        {
            return;
        }

        var kept = Math.Min(windows.Count, screens.Count);
        for (var index = 0; index < kept; index++)
        {
            place(windows[index], screens[index]);
        }

        for (var index = windows.Count - 1; index >= kept; index--)
        {
            closeDropped(windows[index]);
            windows.RemoveAt(index);
        }
    }
}
