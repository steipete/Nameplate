using System.Text.Json;

namespace Nameplate.Core;

public static class SettingsReload
{
    public static LocalSettings Choose(string? json, bool unreadable, LocalSettings previous)
    {
        if (unreadable)
        {
            return previous;
        }

        if (json is null)
        {
            return new LocalSettings();
        }

        try
        {
            return JsonSerializer.Deserialize<LocalSettings>(json, JsonOptions.Default) ?? previous;
        }
        catch (JsonException)
        {
            return previous;
        }
    }
}
