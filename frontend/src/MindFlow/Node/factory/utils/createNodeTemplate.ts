/** @format */

import { NodeData } from "@/MindFlow/types";
import { Node } from "@xyflow/react";

/**
 * Creates a template for a new cell node
 * This preserves the template creation functionality from the legacy CellNode folder
 *
 * @param params Object containing node creation parameters
 * @returns A new custom node configuration
 */
export const createNodeTemplate = (
  params: {
    id: string;
    position: { x: number; y: number };
    eventNode?: Node<NodeData>;
  } & Record<string, any>,
  type: string = "cellnode"
): Node<NodeData> => {
  const { id, position, eventNode } = params;

  // Determine the level based on parent node
  const level = eventNode?.data.level;

  // Create the node with proper structure
  return {
    id,
    type: type,
    data: {
      label: params.label || "New Concept",
      level,
      parent: eventNode?.id,
      subject: eventNode?.data.subject || "general",
      nodeLevel: params.nodeLevel || "basic",
      details: params.details ?? "",
    },
    position,
    parentId: eventNode?.parentId,
    // Add extent property at the node level to match nodesData structure
    extent: eventNode?.parentId ? "parent" : undefined,
    origin: [0.0, 0.5],
  };
};