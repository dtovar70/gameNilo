using System;
using UnityEngine;

namespace GameTwo
{
    internal sealed class LaundryDoll : IDisposable
    {
        public readonly Transform Root;
        public CharacterController Controller { get; }
        public Vector3 Position => Root.position;
        public bool Grounded => Controller.isGrounded;
        public Vector3 Facing => visual.Facing;
        public Transform LanternGrip => visual.LanternGrip;
        public float LanternLiftDuration => visual.LanternLiftDuration;
        public float KnockdownDuration => visual.KnockdownDuration;
        public float StonePushDuration => visual.StonePushDuration;
        public bool HasStickActions => visual.HasStickActions;
        public float StickPickupDuration => visual.StickPickupDuration;
        public float StickThrowDuration => visual.StickThrowDuration;
        public Transform StickHand => visual.StickHand;
        internal NiloVisual.BottleGrip StickGrip => visual.StickGrip;
        internal float StickHoldBlend => visual.StickHoldBlend;

        const float JumpSpeed = 6.45f;
        const float StandingHeight = 1.22f;
        const float CoverHeight = .73f;
        internal static readonly Vector2 PathDepth = new Vector2(-2.25f, 2.25f);
        readonly NiloVisual visual;
        readonly Func<float, Vector2> depthAt;
        float rise;
        Vector3 strideVelocity;
        bool landingJump;

        public LaundryDoll(Transform parent, AnimationClip wakeClip = null, Texture2D sleepingFace = null,
            AnimationClip climbClip = null, Func<float, Vector2> depthAt = null)
        {
            this.depthAt = depthAt;
            Root = new GameObject("Nilo").transform;
            Root.SetParent(parent, false);
            Root.gameObject.layer = 2;
            Controller = Root.gameObject.AddComponent<CharacterController>();
            Controller.radius = 0.22f;
            Controller.height = StandingHeight;
            Controller.center = Vector3.up * (StandingHeight * .5f);
            Controller.stepOffset = 0.23f;
            Controller.minMoveDistance = 0f;
            visual = new NiloVisual(Root, wakeClip, sleepingFace, climbClip);
        }

        public void Teleport(Vector3 point)
        {
            Controller.enabled = false;
            Root.position = point;
            Controller.enabled = true;
            rise = 0;
            strideVelocity = Vector3.zero;
            landingJump = false;
            visual.Reset();
        }

        public void PickUp(Vector3 point) => visual.PickUp(point - Position);
        public bool ApproachStake(Vector3 target, float delta)
        {
            Resize(StandingHeight);
            strideVelocity = Vector3.zero;
            Vector3 start = Position;
            Vector3 walk = target - start;
            walk.y = 0f;
            Controller.Move(Vector3.ClampMagnitude(walk, 1.52f * delta) - Vector3.up * (2.1f * delta));
            Vector3 moved = Position - start;
            moved.y = 0f;
            visual.Update(Vector2.zero, moved, Grounded, false, 0f, false, false, false, delta);
            walk -= moved;
            return walk.sqrMagnitude <= .0001f && Grounded;
        }

        public void BeginStakePull(Vector3 toward)
        {
            rise = -2f;
            strideVelocity = Vector3.zero;
            landingJump = false;
            visual.BeginStakePull(toward);
        }

        public void SampleStakePull(float seconds) => visual.SampleStakePull(seconds);
        public void BeginLanternLift(Vector3 point) => visual.BeginLanternLift(point - Position);
        public void SampleLanternLift(float seconds, float delta) => visual.SampleLanternLift(seconds, delta);
        public void CarryLantern() => visual.CarryLantern();
        public void BeginStonePush()
        {
            strideVelocity = Vector3.zero;
            landingJump = false;
            Resize(StandingHeight);
            visual.BeginStonePush();
        }
        public void SampleStonePush(float seconds, Vector3 support, Vector3 stone, float contact)
        {
            visual.SampleStonePush(seconds, support - Position);
            visual.HoldStoneContact(stone, contact);
        }

        internal bool Presses(Collider surface, Vector2 input, Vector3 direction, float contactSlack = .01f)
        {
            if (!Grounded || !surface || !surface.enabled ||
                Vector2.Dot(input, new Vector2(direction.x, direction.z)) <= .12f)
                return false;

            Bounds body = Controller.bounds;
            float radius = Controller.radius;
            Vector3 axis = body.center;
            axis.y = Mathf.Clamp(surface.bounds.center.y, body.min.y + radius, body.max.y - radius);
            Vector3 contact = surface.ClosestPoint(axis) - axis;
            float distance = contact.magnitude;
            return distance <= radius + Controller.skinWidth + contactSlack && distance > .001f &&
                Vector3.Dot(contact, direction) >= distance * .55f;
        }

        public float PushBraced(Vector3 target, Vector3 stone, float speed, float delta)
        {
            Resize(StandingHeight);
            strideVelocity = Vector3.zero;
            landingJump = false;
            Vector3 start = Position;
            Vector3 flat = target - start;
            flat.y = 0f;
            Controller.Move(Vector3.ClampMagnitude(flat, speed * delta) + Vector3.down * (2.2f * delta));
            Vector3 moved = Position - start;
            moved.y = 0f;
            visual.Update(Vector2.right * .2f, moved, Grounded, false, 0f, false, false, false, delta);
            visual.SampleBracedPush(stone, delta);
            return Mathf.Max(0f, moved.x);
        }

        public void PushCrate(Vector3 target, Vector3 contact, Vector3 direction, float speed, float delta)
        {
            WalkBraced(target, direction, speed, delta);
            visual.SampleCratePush(contact, direction, delta);
        }

        public void PushRoundedStone(Vector3 target, Vector3 center, Collider surface, float speed, float delta)
        {
            WalkBraced(target, Vector3.right, speed, delta);
            visual.SampleRoundedStonePush(center, surface, delta);
        }

        void WalkBraced(Vector3 target, Vector3 direction, float speed, float delta)
        {
            Resize(StandingHeight);
            strideVelocity = Vector3.zero;
            landingJump = false;
            Vector3 start = Position;
            Vector3 flat = target - start;
            flat.y = 0f;
            Controller.Move(Vector3.ClampMagnitude(flat, speed * delta) + Vector3.down * (2.2f * delta));
            Vector3 moved = Position - start;
            moved.y = 0f;
            visual.Update(new Vector2(direction.x, direction.z) * .2f, moved, Grounded, false, 0f, false, false, false, delta);
        }

        public void EndBracedPush() => visual.EndBracedPush();

        public void BeginStickAction(Vector3 direction)
        {
            strideVelocity = Vector3.zero;
            rise = -2f;
            landingJump = false;
            visual.BeginStickAction(direction);
        }

        public void SampleStickAction(bool throwing, float seconds, float delta, float support = 0f)
        {
            Resize(StandingHeight);
            Controller.Move(Vector3.down * (2f * delta));
            visual.SampleStickAction(throwing, seconds, support);
        }

        public void AlignStickPickup(Vector3 contact, float weight) => visual.AlignStickPickup(contact, weight);
        public void HoldStick() => visual.HoldStick();
        public void ReleaseStickPose() => visual.ReleaseStickPose();

        public void BeginNetCapture()
        {
            strideVelocity = Vector3.zero;
            landingJump = false;
            rise = 0f;
            visual.EndBracedPush();
            Controller.enabled = false;
        }

        public void SampleNetCapture(Vector3 position, float delta)
        {
            Root.position = position;
            visual.HoldCrouched(visual.Facing, delta);
        }

        public void BeginKnockdown(Vector3 point)
        {
            strideVelocity = Vector3.zero;
            landingJump = false;
            rise = Mathf.Min(0f, rise);
            visual.BeginKnockdown(point - Position);
        }

        public void SampleKnockdown(float seconds, float delta)
        {
            if (Controller.enabled && !Grounded)
            {
                rise = Mathf.Max(rise - 17.5f * delta, -17f);
                Controller.Move(Vector3.up * (rise * delta));
            }
            visual.SampleKnockdown(seconds);
        }

        public bool MoveInCover(Vector3 point, bool crouched, float delta)
        {
            Resize(crouched ? CoverHeight : StandingHeight);
            strideVelocity = Vector3.zero;
            Vector3 start = Position;
            Vector3 flat = point - start;
            flat.y = 0f;
            float speed = crouched ? 1.12f : 1.48f;
            Controller.Move(Vector3.ClampMagnitude(flat, speed * delta) + Vector3.down * (2f * delta));
            Vector3 displacement = Position - start;
            displacement.y = 0f;
            visual.Update(Vector2.zero, displacement, true, false, 0f, crouched, false, false, delta);
            return (flat - displacement).sqrMagnitude < .025f * .025f;
        }

        public bool HoldCrouched(Vector3 direction, float delta)
        {
            PlantInCover(delta);
            return visual.HoldCrouched(direction, delta);
        }

        public bool TurnCrouched(Vector3 direction, float delta)
        {
            PlantInCover(delta);
            return visual.TurnCrouched(direction, delta);
        }

        void PlantInCover(float delta)
        {
            Resize(CoverHeight);
            Controller.Move(Vector3.down * (2f * delta));
        }

        public void SampleWake(float seconds) => visual.SampleWake(seconds);
        public void FinishWake() => visual.FinishWake();

        public void BeginClimb()
        {
            Controller.enabled = false;
            visual.BeginClimb();
        }

        public void SampleClimb(Vector3 position, float seconds, float blend)
        {
            Root.position = position;
            visual.SampleClimb(seconds, blend);
        }

        public void EndClimb(Vector3 position) => Teleport(position);

        public bool Move(Vector2 input, bool jump, bool quiet, bool sprint, bool hidden, float dt)
        {
            bool wasGrounded = Grounded;
            float height = hidden ? CoverHeight : quiet ? .85f : StandingHeight;
            Resize(height);
            if (Grounded && rise < 0f) rise = -2f;
            bool planting = wasGrounded && visual.PlantingLanding;
            if (planting) landingJump |= jump && !hidden && !quiet;
            else
            {
                if ((jump || landingJump) && wasGrounded && !hidden && !quiet) rise = JumpSpeed;
                landingJump = false;
            }
            rise = Mathf.Max(rise - 17.5f * dt, -17f);
            bool walking = Grounded && rise <= 0f && !quiet && !sprint && !hidden;
            float speed = hidden ? 0f : quiet ? .92f : sprint ? 3.32f : walking ? 1.37f : 2.18f;
            Vector3 target = new Vector3(input.x, 0f, input.y * .71f) * speed;
            float acceleration = input.sqrMagnitude > .001f ? 13.5f : 18.5f;
            strideVelocity = walking ? Vector3.MoveTowards(strideVelocity, target, acceleration * dt) : target;
            if (planting) strideVelocity = Vector3.zero;
            Vector3 displacement = (strideVelocity + Vector3.up * rise) * dt;
            Vector3 start = Position;
            Vector2 lane = depthAt?.Invoke(start.x + displacement.x) ?? PathDepth;
            displacement.z = Mathf.Clamp(start.z + displacement.z, lane.x, lane.y) - start.z;
            Controller.Move(displacement);

            Vector3 moved = Position - start;
            bool grounded = Grounded;
            bool landed = !wasGrounded && grounded && rise < -2.65f;
            if (landed) strideVelocity = Vector3.zero;
            float verticalSpeed = dt > 0f ? moved.y / dt : rise;
            float airPhase = Mathf.InverseLerp(JumpSpeed, -JumpSpeed, verticalSpeed);
            moved.y = 0f;
            return visual.Update(input, moved, grounded, landed, airPhase, quiet, sprint, hidden, dt);
        }

        public void Dispose() => visual.Dispose();

        void Resize(float height)
        {
            if (Mathf.Approximately(Controller.height, height)) return;
            Controller.height = height;
            Controller.center = Vector3.up * (.5f * height);
        }
    }

    internal sealed class LaundryWarden
    {
        public enum Mood { Patrol, Check, Chase }
        public Mood State { get; private set; }
        public Vector3 Position => root.position;
        readonly Transform root, head;
        readonly Transform[] legs = new Transform[3];
        readonly Light eye;
        Vector3 target;
        float timer, stride, arrive;
        bool forward = true;
        const float Start = 28.6f, End = 46.1f;

        public LaundryWarden(Transform parent, LaundrySet set)
        {
            root = set.Pivot(parent, "Vigilante de calderas", Vector3.zero);
            Material mask = set.Clay("Esmalte hueso", new Color32(146, 142, 121, 255), .31f);
            Material hide = set.Clay("Hule ennegrecido", new Color32(52, 61, 57, 255), .17f);
            set.Form(root, "Caldera", PrimitiveType.Capsule, new Vector3(0, 1.32f, 0),
                new Vector3(.94f, .87f, .75f), hide);
            set.Form(root, "Coraza", PrimitiveType.Cube, new Vector3(.18f, 1.42f, 0),
                new Vector3(.65f, .63f, .79f), set.Iron);
            set.Form(root, "Válvula dorsal", PrimitiveType.Cylinder, new Vector3(-.26f, 2.04f, 0),
                new Vector3(.31f, .19f, .33f), set.Brass);
            head = set.Pivot(root, "Cabezal", new Vector3(.3f, 1.93f, 0f));
            set.Form(head, "Máscara esmaltada", PrimitiveType.Sphere, new Vector3(.12f, .14f, 0),
                new Vector3(.53f, .57f, .65f), mask);
            set.Form(head, "Visor de presión", PrimitiveType.Cylinder, new Vector3(.38f, .19f, 0),
                new Vector3(.27f, .047f, .27f), set.Iron).Rotate(0, 0, 90);
            set.Form(head, "Resplandor del visor", PrimitiveType.Sphere, new Vector3(.433f, .19f, 0),
                new Vector3(.064f, .14f, .15f), set.Alert);
            eye = set.Lamp(head, new Vector3(.46f, .19f, 0), new Color32(255, 126, 45, 255), 3.4f, 1.3f);
            for (int i = 0; i < legs.Length; i++)
            {
                float lateral = (i - 1) * .39f;
                legs[i] = set.Pivot(root, "Pata articulada " + (i + 1), new Vector3(i == 1 ? -.26f : .11f, .92f, lateral));
                set.Form(legs[i], "Pistón", PrimitiveType.Capsule, new Vector3(0, -.28f, 0),
                    new Vector3(.19f, .34f, .19f), set.Iron);
                set.Form(legs[i], "Abrazadera", PrimitiveType.Sphere, new Vector3(0, -.37f, 0),
                    Vector3.one * .23f, set.Brass);
                set.Form(legs[i], "Zapata", PrimitiveType.Cube, new Vector3(.075f, -.86f, 0),
                    new Vector3(.39f, .13f, .22f), hide);
            }
            Reset();
        }

        public void Reset()
        {
            root.position = new Vector3(41f, 0, -.68f);
            root.rotation = Quaternion.identity;
            State = Mood.Patrol;
            forward = true;
            timer = arrive = 0;
            target = new Vector3(End, 0, -.65f);
        }

        public void Hear(Vector3 point, float radius)
        {
            if (State == Mood.Chase || point.x < Start - 2.4f || point.x > End + 1f ||
                Vector3.Distance(point, Position) > radius) return;
            target = Allowed(point);
            timer = 3.2f;
            State = Mood.Check;
        }

        public bool Advance(Vector3 player, bool hiding, bool quiet, float dt)
        {
            Vector3 toPlayer = player - Position;
            float distance = toPlayer.magnitude;
            bool seen = !hiding && player.x > Start - 2.1f && player.x < End + .5f &&
                distance < (quiet ? 2.15f : 4.4f) && player.y < .95f &&
                Vector3.Dot(root.right, toPlayer.normalized) > .32f &&
                !Physics.Linecast(Position + Vector3.up * 1.45f, player + Vector3.up * .82f, 1);
            if (seen)
            {
                State = Mood.Chase;
                timer = 2.2f;
                target = Allowed(player);
            }
            else if (State != Mood.Patrol && (timer -= dt) <= 0)
            {
                State = Mood.Patrol;
                target = new Vector3(forward ? End : Start, 0, forward ? -.65f : .65f);
            }

            if (State == Mood.Patrol && (target - Position).sqrMagnitude < .045f)
            {
                arrive += dt;
                if (arrive >= 0.9f)
                {
                    arrive = 0;
                    forward = !forward;
                    target = new Vector3(forward ? End : Start, 0, forward ? -.65f : .65f);
                }
            }
            Vector3 offset = target - Position;
            float speed = State == Mood.Chase ? 2.75f : State == Mood.Check ? 1.92f : 1.23f;
            float stepping = Mathf.Min(speed * dt, offset.magnitude);
            if (offset.sqrMagnitude > .002f)
            {
                Quaternion face = Quaternion.Euler(0, Mathf.Atan2(-offset.z, offset.x) * Mathf.Rad2Deg, 0);
                root.rotation = Quaternion.Slerp(root.rotation, face, 1f - Mathf.Exp(-8f * dt));
                root.position = Vector3.MoveTowards(Position, target, stepping);
            }
            stride += stepping * 6f;
            float moving = stepping > .001f ? 1f : .12f;
            for (int i = 0; i < legs.Length; i++)
                legs[i].localRotation = Quaternion.Euler(0, 0, Mathf.Sin(stride + 2.0944f * i) * 23f * moving);
            head.localRotation = Quaternion.Euler(0, Mathf.Sin(stride * .34f) * 8f, -Mathf.Sin(stride) * 4f);
            eye.intensity = State == Mood.Chase ? 2.2f : State == Mood.Check ? 1.6f : .8f;
            return !hiding && State == Mood.Chase && distance < .74f;
        }

        static Vector3 Allowed(Vector3 point) =>
            new Vector3(Mathf.Clamp(point.x, Start, End), 0, Mathf.Clamp(point.z, -1.9f, 1.9f));
    }
}
