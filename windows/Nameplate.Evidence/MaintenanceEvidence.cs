using System.ComponentModel;
using System.Diagnostics;
using System.IO;
using System.Runtime.InteropServices;
using System.Text.Json;
using System.Windows;
using System.Windows.Interop;
using System.Windows.Media;
using System.Windows.Threading;
using Nameplate.Core;
using Forms = System.Windows.Forms;

namespace Nameplate.App;

internal static class MaintenanceEvidence
{
    public static void Run(string output)
    {
        if (SynchronizationContext.Current is not DispatcherSynchronizationContext)
            throw new InvalidOperationException("Runtime evidence needs the WPF dispatcher context.");
        var directory = Directory.CreateTempSubdirectory("nameplate-settings-");
        try
        {
            using var config = new ConfigStore(
                Path.Combine(directory.FullName, "fleet.json"),
                Path.Combine(directory.FullName, "settings.json"));
            RunChecks(output, config);
        }
        finally
        {
            directory.Delete(recursive: true);
        }
    }

    private static void RunChecks(string output, ConfigStore config)
    {
        var results = new Dictionary<string, bool>();
        void Check(string name, bool value, bool expected = true)
        {
            results[name] = value;
            if (value != expected) throw new InvalidOperationException($"{name}: expected {expected}, got {value}");
        }
        var screen = Forms.Screen.PrimaryScreen!;
        var settings = new LocalSettings
        {
            Name = "Synthetic evidence", Color = "#1D9E75", Glyph = "★",
            Layers = new() { FrameEnabled = false, TagEnabled = false },
        };
        config.Save(settings);
        File.WriteAllText(config.SettingsPath, "{");
        config.Reload();
        Check("malformed_settings_retained", config.Settings == settings);
        File.Delete(config.SettingsPath);
        config.Reload();
        Check("missing_settings_reset", config.Settings == new LocalSettings());
        config.Save(settings);

        var backdropClicks = 0;
        var backdrop = new Window { WindowStyle = WindowStyle.None, ResizeMode = ResizeMode.NoResize, Background = new SolidColorBrush(Color.FromRgb(15, 20, 26)), Topmost = false };
        backdrop.MouseDown += (_, _) => backdropClicks++;
        backdrop.Show();
        NativeMethods.PositionWindow(new WindowInteropHelper(backdrop).Handle, screen.Bounds);
        Pump(300);
        static bool HasAttention() => Application.Current.Windows.OfType<AttentionWindow>().Any();
        OverlayManager Manager(bool failHook) => new(config,
            failHook ? _ => throw new Win32Exception("Synthetic hook failure") : null);
        using (var manager = Manager(true))
        {
            manager.ShowAttention(new AttentionRequest { Message = "Synthetic sticky attention" });
            Pump(300);
            Capture("hook-fallback.png");
            var center = new NativePoint(screen.Bounds.Left + screen.Bounds.Width / 2, screen.Bounds.Top + screen.Bounds.Height / 2);
            var corner = new NativePoint(screen.Bounds.Left + 30, screen.Bounds.Top + 30);
            var backdropHandle = new WindowInteropHelper(backdrop).Handle;
            Check("fallback_card_interactive", WindowFromPoint(center) != backdropHandle);
            Check("fallback_outside_forwards", WindowFromPoint(corner) == backdropHandle);
            Click(center);
            Pump(250);
            Check("fallback_card_dismisses", !HasAttention());
            manager.ShowAttention(new AttentionRequest { Message = "Synthetic timed attention", Duration = 4 });
            var original = Application.Current.Windows.OfType<AttentionWindow>().ToHashSet();
            var deadline = manager.AttentionExpiresAt ?? throw new InvalidOperationException("Missing attention deadline");
            Pump(1500);
            config.Save(settings with { Layers = settings.Layers with { TagEnabled = true } });
            manager.Rebuild(animate: false);
            Pump(250);
            Capture("attention-after-rebuild.png");
            Check("attention_survives_rebuild", original.Count > 0 && original.SetEquals(Application.Current.Windows.OfType<AttentionWindow>()));
            // A busy dispatcher can run the observer late. Check the deadline itself before waiting for dismissal.
            Check("original_timeout_preserved", manager.AttentionExpiresAt == deadline);
            var wait = Stopwatch.StartNew();
            while (HasAttention() && wait.Elapsed < TimeSpan.FromSeconds(10))
                Pump(50);
            Check("original_timeout_expires", !HasAttention() && manager.AttentionExpiresAt is null);
        }
        config.Save(settings);
        {
            using var manager = Manager(false);
            manager.ShowAttention(new AttentionRequest { Message = "Synthetic global click forwarding" });
            Pump(250);
            Click(new NativePoint(screen.Bounds.Left + 30, screen.Bounds.Top + 30));
            Pump(250);
            Check("global_click_dismisses", !HasAttention());
            Check("global_click_forwarded", backdropClicks > 0);
        }
        backdrop.Close();
        File.WriteAllText(Path.Combine(output, "maintenance.json"), JsonSerializer.Serialize(results, new JsonSerializerOptions { WriteIndented = true }));
        Console.WriteLine(JsonSerializer.Serialize(results));

        void Capture(string name)
        {
            using var bitmap = new System.Drawing.Bitmap(screen.Bounds.Width, screen.Bounds.Height);
            using (var graphics = System.Drawing.Graphics.FromImage(bitmap)) graphics.CopyFromScreen(screen.Bounds.Location, System.Drawing.Point.Empty, screen.Bounds.Size);
            bitmap.Save(Path.Combine(output, name), System.Drawing.Imaging.ImageFormat.Png);
        }
    }

    private static void Pump(int milliseconds)
    {
        var frame = new DispatcherFrame();
        var timer = new DispatcherTimer { Interval = TimeSpan.FromMilliseconds(milliseconds) };
        timer.Tick += (_, _) => { timer.Stop(); frame.Continue = false; };
        timer.Start();
        Dispatcher.PushFrame(frame);
    }
    private static void Click(NativePoint point)
    {
        _ = SetCursorPos(point.X, point.Y);
        mouse_event(2, 0, 0, 0, 0);
        mouse_event(4, 0, 0, 0, 0);
    }
    [StructLayout(LayoutKind.Sequential)]
    private readonly record struct NativePoint(int X, int Y);
    [DllImport("user32.dll")] private static extern nint WindowFromPoint(NativePoint point);
    [DllImport("user32.dll")] private static extern bool SetCursorPos(int x, int y);
    [DllImport("user32.dll")] private static extern void mouse_event(uint flags, uint x, uint y, uint data, nuint extra);
}
