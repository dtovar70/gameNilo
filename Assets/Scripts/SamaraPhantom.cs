using UnityEngine;

namespace GameTwo
{
    public sealed class SamaraPhantom : MonoBehaviour
    {
        public enum Motion { Glide, Run }

        [SerializeField] GameObject animatedModel;
        [SerializeField] AnimationClip glide;
        [SerializeField] AnimationClip run;

        Animator animator;

        void Awake()
        {
            if (animatedModel) animator = animatedModel.GetComponent<Animator>();
        }

        public void Sample(Motion motion, float time)
        {
            AnimationClip clip = motion == Motion.Run ? run : glide;
            if (animatedModel && clip && clip.length > 0f)
            {
                if (animator && animator.enabled) animator.enabled = false;
                clip.SampleAnimation(animatedModel, Mathf.Repeat(time, clip.length));
            }
        }
    }
}
