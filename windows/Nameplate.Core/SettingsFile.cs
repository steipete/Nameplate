using System.Text.Json;

namespace Nameplate.Core;

public static class SettingsFile
{
    public static LocalSettings Load(string path, LocalSettings previous)
    {
        try
        {
            return JsonSerializer.Deserialize<LocalSettings>(File.ReadAllText(path), JsonOptions.Default) ?? previous;
        }
        catch (FileNotFoundException) { return new LocalSettings(); }
        catch (DirectoryNotFoundException) { return new LocalSettings(); }
        catch (JsonException) { return previous; }
        catch (IOException) { return previous; }
        catch (UnauthorizedAccessException) { return previous; }
    }
}
