using System;
using System.Runtime.InteropServices;

namespace Rotlicht;

/// <summary>
/// Colors the whole picture with the Magnification API, the official interface for screen magnifiers.
/// The classic gamma ramp (SetDeviceGammaRamp) is no option: Windows refuses strong red and strong dimming there.
/// Windows removes the effect by itself when the process ends, also after a crash.
/// </summary>
internal sealed class MagnifierScreen : IScreen, IDisposable
{
    private const int Size = 5;
    private readonly bool isReady = MagInitialize();

    public bool Apply(ChannelGains gains) => isReady && MagSetFullscreenColorEffect(Matrix(gains));

    public bool Shows(ChannelGains gains)
    {
        var actual = new float[Size * Size];
        if (!isReady || !MagGetFullscreenColorEffect(actual))
        {
            return false;
        }
        var expected = Matrix(gains);
        for (var i = 0; i < actual.Length; i++)
        {
            if (Math.Abs(actual[i] - expected[i]) > 0.001f)
            {
                return false;
            }
        }
        return true;
    }

    public void Dispose()
    {
        if (isReady)
        {
            MagUninitialize();
        }
    }

    /// <summary>Rows for red, green, blue, alpha and offset. Only the diagonal is used.</summary>
    private static float[] Matrix(ChannelGains gains)
    {
        var matrix = new float[Size * Size];
        double[] diagonal = [gains.Red, gains.Green, gains.Blue, 1, 1];
        for (var i = 0; i < Size; i++)
        {
            matrix[i * Size + i] = (float)diagonal[i];
        }
        return matrix;
    }

    [DllImport("Magnification.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool MagInitialize();

    [DllImport("Magnification.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool MagUninitialize();

    [DllImport("Magnification.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool MagSetFullscreenColorEffect([In] float[] effect);

    [DllImport("Magnification.dll")]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool MagGetFullscreenColorEffect([Out] float[] effect);
}
