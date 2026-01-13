import math
import heapq

# Heuristic function for A* (Euclidean distance)
def heuristic(box, goal_box):
	box_center = ((box[0] + box[1]) / 2, (box[2] + box[3]) / 2)
	goal_center = ((goal_box[0] + goal_box[1]) / 2, (goal_box[2] + goal_box[3]) / 2)
	return math.sqrt((box_center[0] - goal_center[0]) ** 2 + (box_center[1] - goal_center[1]) ** 2)

# Get cost between two adjacent boxes
def cost(box_1, box_2):
	center = ((box_1[0] + box_1[1]) / 2, (box_1[2] + box_1[3]) / 2)
	point = closest_point_in_box(center, box_2)
	return math.sqrt((center[0] - point[0]) ** 2 + (center[1] - point[1]) ** 2)

# Get closest point in a box to a given point
def closest_point_in_box(point, box):
    x, y = point
    x1, x2, y1, y2 = box
    xc = min(max(x, x1), x2 - 1)
    yc = min(max(y, y1), y2 - 1)
    return (xc, yc)

def point_in_box(point, box):
    x, y = point
    x1, x2, y1, y2 = box
    return x1 <= x < x2 and y1 <= y < y2

def find_path(source_point, destination_point, mesh):
	
	# Extract boxes and adjacency from mesh
	boxes = mesh.get('boxes', [])
	adj = mesh.get('adj', {})

	# Identify the source and destination boxes
	source_box = None
	dest_box = None
	for b in boxes:
		if source_box is None and point_in_box(source_point, b):
			source_box = b
		if dest_box is None and point_in_box(destination_point, b):
			dest_box = b
		if source_box is not None and dest_box is not None:
			break

	if source_box is None or dest_box is None:
		print("No path!")
		return [], []

	if source_box == dest_box:
		return [source_point, destination_point], [source_box]

    # Bidirectional A* search initialization
	
	# Priority queues: (f, g, box)
	forward_open = []
	backward_open = []

	g_f = {source_box: 0.0}
	g_b = {dest_box: 0.0}

	parents_f = {source_box: None}
	parents_b = {dest_box: None}

	heapq.heappush(forward_open, (heuristic(source_box, dest_box), 0.0, source_box))
	heapq.heappush(backward_open, (heuristic(dest_box, source_box), 0.0, dest_box))

	closed_f = set()
	closed_b = set()

	meet = None

	while forward_open and backward_open:
		# Expand one node from forward search
		if forward_open:
			f_curr, g_curr, curr = heapq.heappop(forward_open)
			if curr in closed_f:
				pass
			else:
				closed_f.add(curr)
				if curr in closed_b:
					meet = curr
					break
				for nbr in adj.get(curr, []):
					tent = g_f[curr] + cost(curr, nbr)
					if nbr not in g_f or tent < g_f[nbr]:
						g_f[nbr] = tent
						parents_f[nbr] = curr
						heapq.heappush(forward_open, (tent + heuristic(nbr, dest_box), tent, nbr))

        # Expand one node from backward search
		if backward_open:
			f_curr, g_curr, curr = heapq.heappop(backward_open)
			if curr in closed_b:
				pass
			else:
				closed_b.add(curr)
				if curr in closed_f:
					meet = curr
					break
				for nbr in adj.get(curr, []):
					tent = g_b[curr] + cost(curr, nbr)
					if nbr not in g_b or tent < g_b[nbr]:
						g_b[nbr] = tent
						parents_b[nbr] = curr
						heapq.heappush(backward_open, (tent + heuristic(nbr, source_box), tent, nbr))

	# No meeting point is found
	if meet is None:
		print("No path!")
		return [], list(closed_f | closed_b)

	# Reconstruct box path
	forward_path = []
	b = meet
	while b is not None:
		forward_path.append(b)
		b = parents_f.get(b)
	forward_path.reverse()

	backward_path = []
	b = meet
	while b is not None:
		backward_path.append(b)
		b = parents_b.get(b)

	# Combine paths
	full_boxes = forward_path + backward_path[1:]

	# Convert box path to point path
	path_points = []
	path_points.append(source_point)
	for i in range(len(full_boxes) - 1):
		cur = full_boxes[i]
		nxt = full_boxes[i+1]
		if i == 0:
			p = closest_point_in_box(source_point, nxt)
		else:
			center_cur = ((cur[0] + cur[1]) / 2.0, (cur[2] + cur[3]) / 2.0)
			p = closest_point_in_box(center_cur, nxt)
		path_points.append(p)
	path_points.append(destination_point)

	visited = list(closed_f | closed_b)

	return path_points, visited