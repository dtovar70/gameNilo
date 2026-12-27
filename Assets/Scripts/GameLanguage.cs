using UnityEngine;

namespace GameTwo
{
    internal static class GameLanguage
    {
        const string PreferenceKey = "Game2.Language";
        public static bool IsEnglish { get; private set; } = PlayerPrefs.GetString(PreferenceKey, "es") == "en";

        public static void SetEnglish(bool english)
        {
            if (IsEnglish == english) return;
            IsEnglish = english;
            PlayerPrefs.SetString(PreferenceKey, english ? "en" : "es");
            PlayerPrefs.Save();
        }

        public static string Localize(string spanish, string english) => IsEnglish ? english : spanish;
    }
}
