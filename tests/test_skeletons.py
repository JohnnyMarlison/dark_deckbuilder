"""Скелет, движения и падение тела."""

import math

import pytest

from visuals.skeletons.animator import Animator
from visuals.skeletons.ragdoll import Ragdoll
from visuals.skeletons.rig import Pose, Rig
from visuals.sprites.skins import SKINS

STEP = 1 / 60
ACTIONS = ("attack", "cast", "hit", "block")


@pytest.fixture(params=SKINS)
def rig(request, data):
    return Rig(data.skeletons["humanoid"], SKINS[request.param].lengths)


@pytest.fixture
def animator(data):
    return Animator(data.skeletons["humanoid"]["clips"])


def poses(animator, clip, **options):
    animator.play(clip, **options)
    while animator.busy:
        animator.update(STEP)
        yield animator.pose()


def test_bones_stay_connected_in_every_pose(rig, animator):
    for clip in ACTIONS:
        for pose in poses(animator, clip):
            joints = rig.place(pose)
            for leg in rig.legs:
                knee = joints[leg["upper"]].at(0, rig.bones[leg["upper"]].length)
                ankle = joints[leg["lower"]].at(0, rig.bones[leg["lower"]].length)
                assert knee == pytest.approx(joints[leg["lower"]][:2])
                assert ankle == pytest.approx(joints[leg["foot"]][:2], abs=0.2)


def test_feet_do_not_sink_or_slide_in_stance(rig, animator):
    for _ in range(240):
        animator.update(STEP)
        joints = rig.place(animator.pose())
        for leg in rig.legs:
            assert joints[leg["foot"]][:2] == pytest.approx(leg["stand"], abs=0.2)


def test_breathing_moves_chest_and_wounded_breathes_faster(rig, animator):
    def way(wounded):
        animator.wounded = wounded
        heights = []
        for _ in range(200):
            animator.update(STEP)
            heights.append(rig.place(animator.pose())["chest"].y)
        return sum(abs(b - a) for a, b in zip(heights, heights[1:]))

    calm = way(False)
    assert calm > 2
    assert way(True) > calm * 1.5


def test_impact_happens_once_and_at_full_reach(animator):
    hits = []
    animator.play("attack", on_impact=lambda: hits.append(animator.pose().dash))
    while animator.busy:
        animator.update(STEP)
    assert hits == [pytest.approx(1, abs=0.05)]


def test_interrupted_attack_still_lands(animator):
    """Иначе сцена боя вечно ждала бы удара."""
    hits = []
    animator.play("attack", on_impact=lambda: hits.append(1))
    animator.update(STEP)
    animator.play("hit")
    assert hits == [1]


def test_new_action_continues_from_current_pose(rig, animator):
    animator.play("attack")
    for _ in range(18):
        animator.update(STEP)
    before = rig.place(animator.pose())["hand_near"]
    animator.play("hit")
    after = rig.place(animator.pose())["hand_near"]
    assert math.dist(before[:2], after[:2]) < 3


def test_recoil_fades(animator):
    animator.push(14)
    animator.update(0.05)
    assert abs(animator.pose().root[0]) > 0.5
    for _ in range(120):
        animator.update(STEP)
    idle = Animator({"idle": {"loop": True, "keys": [{"t": 0}, {"t": 1}]}})
    assert animator.pose().angles.get("cape", 0) == pytest.approx(idle.pose().angles.get("cape", 0), abs=5)


@pytest.mark.parametrize("force", [1.2, 1.5, 1.8])
def test_body_falls_back_and_calms_down(rig, animator, force):
    animator.play("hit")
    animator.update(0.1)
    joints = rig.place(animator.pose())
    body = Ragdoll(rig, joints, force)
    for _ in range(600):
        body.update(STEP)
        for joint in body.joints().values():
            assert all(map(math.isfinite, joint))
            assert -1 < joint.y < 215
    assert body.asleep
    lying = body.joints()
    assert lying["head"].x < lying["hips"].x  # от удара спереди падают на спину
    assert max(lying[name].y for name in ("head", "chest", "hips")) < 45
    for name, bone in rig.bones.items():
        first, last = body._ends[name]
        assert math.hypot(first.x - last.x, first.y - last.y) == pytest.approx(bone.length, rel=0.08)


def test_long_frame_does_not_break_the_fall(rig):
    body = Ragdoll(rig, rig.place(Pose()))
    for _ in range(100):
        body.update(1.5)
    assert all(-1 < joint.y < 215 for joint in body.joints().values())
