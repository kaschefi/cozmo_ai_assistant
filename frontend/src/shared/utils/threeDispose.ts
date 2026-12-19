import * as THREE from 'three';

function disposeMaterial(mat: THREE.Material): void {
  const rec = mat as unknown as Record<string, unknown>;
  for (const key of Object.keys(rec)) {
    const val = rec[key];
    if (val instanceof THREE.Texture) {
      val.dispose();
    }
  }
  mat.dispose();
}

/**
 * Recursively disposes geometries, materials, and textures attached to a Three.js Object3D tree.
 */
export function disposeObject3D(root: THREE.Object3D): void {
  root.traverse((obj) => {
    if ('geometry' in obj) {
      const geo = (obj as THREE.Mesh).geometry;
      if (geo && typeof geo.dispose === 'function') {
        geo.dispose();
      }
    }
    if ('material' in obj) {
      const mat = (obj as THREE.Mesh).material;
      if (Array.isArray(mat)) {
        mat.forEach(disposeMaterial);
      } else if (mat) {
        disposeMaterial(mat);
      }
    }
  });
}

/**
 * Removes all children from a Three.js Group after disposing their GPU resources.
 */
export function clearAndDisposeGroup(group: THREE.Group): void {
  while (group.children.length > 0) {
    const child = group.children[0];
    disposeObject3D(child);
    group.remove(child);
  }
}
