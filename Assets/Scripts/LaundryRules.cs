using static GameTwo.GameLanguage;

namespace GameTwo
{
    public enum StationKind { Fuse, Power, Hide, Key, Exit }

    public sealed class LaundryRules
    {
        public bool HasFuse { get; private set; }
        public bool Powered { get; private set; }
        public bool HasKey { get; private set; }
        public bool Finished { get; private set; }
        public int Caught { get; private set; }

        public float CheckpointX => HasKey ? 69f : Powered ? 23.5f : 0.8f;

        public bool Use(StationKind kind)
        {
            if (Finished) return false;
            switch (kind)
            {
                case StationKind.Fuse:
                    if (HasFuse || Powered) return false;
                    HasFuse = true;
                    return true;
                case StationKind.Power:
                    if (!HasFuse) return false;
                    HasFuse = false;
                    Powered = true;
                    return true;
                case StationKind.Key:
                    if (!Powered || HasKey) return false;
                    HasKey = true;
                    return true;
                case StationKind.Exit:
                    if (!HasKey) return false;
                    Finished = true;
                    return true;
                default:
                    return false;
            }
        }

        public void RegisterCatch()
        {
            if (!Finished) Caught++;
        }

        public string Objective => Finished ? Localize("Has salido de la lavandería.", "You escaped the laundry.")
            : HasKey ? Localize("Abre la puerta de servicio.", "Open the service door.")
            : Powered ? Localize("Cruza la sala inundada y busca la llave.", "Cross the flooded room and find the key.")
            : HasFuse ? Localize("Lleva el fusible al tablero.", "Take the fuse to the fuse box.")
            : Localize("Busca el fusible en la lavandería.", "Find the fuse in the laundry.");

        public string Prompt(StationKind kind)
        {
            switch (kind)
            {
                case StationKind.Fuse: return Localize("Recoger fusible", "Pick up fuse");
                case StationKind.Power: return HasFuse ? Localize("Colocar fusible", "Insert fuse") :
                    Localize("Falta el fusible", "Fuse needed");
                case StationKind.Hide: return Localize("Esconderse", "Hide");
                case StationKind.Key: return Localize("Recoger llave", "Pick up key");
                case StationKind.Exit: return HasKey ? Localize("Abrir puerta", "Open door") :
                    Localize("Cerrada con llave", "Door locked");
                default: return "";
            }
        }
    }
}
