namespace Nameplate.App;

internal static class AttentionRebuild
{
    public static void Apply<TWindow, TScreen>(
        bool screensChanged,
        List<TWindow> windows,
        IReadOnlyList<TScreen> screens,
        Action<TWindow, TScreen> place,
        Action<TWindow> closeDropped,
        Func<TScreen, TWindow>? create = null)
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
        if (create is not null)
        {
            for (var index = windows.Count; index < screens.Count; index++)
                windows.Add(create(screens[index]));
        }
    }
}
