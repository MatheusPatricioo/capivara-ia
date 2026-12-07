class_name WorldInventory
extends RefCounted

## What each interaction point is good for, as needs the brain matches her problems
## against. A point missing here is still a place she can go, just not a resource for a
## problem. Need ids use lowercase letters, digits and underscores, like the point ids.
const NEEDS_BY_POINT: Dictionary = {
	&"pond": ["thirst", "cooling_off"],
	&"food_bowl": ["hunger"],
	&"dog_house": ["comfort"],
	&"gazebo": ["shelter_from_rain", "shade"],
	&"computer": ["curiosity"],
	&"writing_desk": ["writing"],
	&"mailbox": ["talk_to_creator"],
	&"bucket": ["carry_water"],
	&"flower_bed": ["gardening"],
}


## The world_inventory message: every interaction point in the tree that meets some need.
static func message_for(tree: SceneTree) -> Dictionary:
	var things: Array[Dictionary] = []
	for node: Node in tree.get_nodes_in_group(InteractionPoint.GROUP):
		var point: InteractionPoint = node as InteractionPoint
		if point == null or not NEEDS_BY_POINT.has(point.point_id):
			continue
		things.append({"thing": String(point.point_id), "meets": NEEDS_BY_POINT[point.point_id]})
	return {"type": "world_inventory", "things": things}
