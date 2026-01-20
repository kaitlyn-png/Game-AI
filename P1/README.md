# P1: Navmesh Pathfinding
A bidirectional A* search algorithm to solve the problem of finding paths in navmeshes created from user-provided images

## 📂 Project Structure

```bash
input/
-- .gif
-- .png
-- .mesh.pickle
-- .mesh.png

src/
-- Dijkstra Forward Search/
-- __pycache__/
-- nm_interactive.py
-- nm_meshbuilder.py
-- nm_pathfinder.py

try-scipy/
-- pyproject.toml
-- uv.lock
```

In order to test your pathfinder you need to execute the following command (assuming you are in the /src folder) in the terminal:
``` $ python nm_interactive.py ../input/homer.png ../input/homer.png.mesh.pickle 2 ```
