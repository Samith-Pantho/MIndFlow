/** @format */
import { Edge, MarkerType, Node, ReactFlow, SelectionMode, useOnSelectionChange, useReactFlow } from "@xyflow/react";
import { memo, useEffect, useCallback, useRef, useMemo, useState } from "react";
import useNodeSelection from "../Node/hooks/useNodeSelect";
import { useEdgeSelect } from "../Edge/hooks/useEdgeSelect";
import { VIEWPORT_CONSTRAINTS } from "../constants";
import { useConnectionOperations } from "../Node/hooks/useConnectionOperations";
import { useNodeTypeRegistry } from "../Node/registry/nodeTypeRegistry";
import { useSelect } from "../Select/contexts/SelectContext";
import { useNodeContext } from "../Node/context/useNodeContext";
import { useEdgeContext } from "../Edge/store/useEdgeContext";
// Import the grid controls registration
import { useLayoutContext } from "@jalez/react-flow-automated-layout";
import { useEdgeTypeRegistry } from "../Edge/registry/edgeTypeRegistry";
import { ensureEdgeTypesRegistered } from "../Edges/registerBasicEdgeTypes";
import { ensureNodeTypesRegistered } from "../Nodes/registerBasicNodeTypes";
import { useNotifications } from "../Notifications";
import UnifiedControlsPanel from "../Controls/registry/UnifiedControlsPanel";
import { getNodeType } from "../Node/store/NodeTypeStoreInitializer";
import { UnifiedStyleManager } from "../Node/factory/utils/UnifiedStyleManager";


const defaultEdgeOptions = {
  zIndex: 10000, //WARNING: THIS NEEDS TO BE HIGHER THAN THE Z-INDEX OF THE NODE OVERLAY
  type: "default",
  //animated: true,
  markerEnd: { type: MarkerType.ArrowClosed, width: 26, height: 26 },
};

export interface FlowProps {
  children?: React.ReactNode;
}

/**
 * Core Flow component that renders the main ReactFlow diagram
 */
export const Flow: React.FC<FlowProps> = memo(({ children }) => {
  const { applyLayout, autoLayout } = useLayoutContext();
  const { visibleEdges, onEdgesChange } = useEdgeContext();
  const selectedNodesRef = useRef<any[]>([]);
  const selectedEdgesRef = useRef<any[]>([]);
  const droppedRef = useRef(false); // prevents auto-layout from firing right after a drop
  const { screenToFlowPosition } = useReactFlow();

  const { nodeTypes } = useNodeTypeRegistry();
  const { edgeTypes } = useEdgeTypeRegistry();

  // Ensure both node and edge types are registered on component mount
  useEffect(() => {
    const initializeNodeTypes = async () => {
      try {
        ensureEdgeTypesRegistered();
        await ensureNodeTypesRegistered();
        console.log("✅ All node and edge types registered successfully");
      } catch (error) {
        console.error("❌ Failed to register node types:", error);
      }
    };
    
    initializeNodeTypes();
  }, []);

  const memoizedNodeTypes = useMemo(() => nodeTypes, [nodeTypes]);
  const memoizedEdgeTypes = useMemo(() => edgeTypes, [edgeTypes]);

    const onChange = useCallback(
      ({ nodes, edges }: { nodes: Node[]; edges: Edge[] }) => {
        selectedNodesRef.current = nodes;
        selectedEdgesRef.current = edges;
      },
      []
    );
  
    useOnSelectionChange({
      onChange,
    });
  const {
    nodes,
    nodeMap,
    localNodes,
    isNewState,
    changeStateAge,
    onNodesChange,
    onNodeDragStart,
    onNodeDrag,
    onNodeDragStop,
    isDragging,
    addNode,
  } = useNodeContext();

  const { filteredNodes } = useMemo(() => {
    const sourceNodes = isDragging ? localNodes : nodes;
    const visibleNodes = sourceNodes.filter(node => !node.hidden);
    
    // Deduplicate nodes by ID
    const nodeIdMap = new Map<string, Node<any>>();
    visibleNodes.forEach(node => nodeIdMap.set(node.id, node));
    
    return { filteredNodes: Array.from(nodeIdMap.values()) };
  }, [nodes, localNodes, isDragging]);

  const coloredVisibleEdges = useMemo(() => {
    return visibleEdges.map((edge) => {
      const sourceNode = edge.source ? nodeMap.get(edge.source) : undefined;
      let sourceColor = '#000000';

      if (sourceNode?.data?.nodeColor) {
        sourceColor = sourceNode.data.nodeColor as string;
      } else if (sourceNode) {
        const sourceConfig = sourceNode.type ? getNodeType(String(sourceNode.type)) : null;
        if (sourceConfig) {
          sourceColor = UnifiedStyleManager.generateStyleConfig(
            sourceConfig,
            sourceNode.data ?? {},
            {
              selected: false,
              expanded: false,
              isProcessing: false,
              hasError: false,
              isCompleted: false,
            }
          ).backgroundColor;
        }
      }

      return {
        ...edge,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: sourceColor,
          width: 26,
          height: 26,
        },
      };
    });
  }, [visibleEdges, nodeMap]);



  useEffect(() => {
    if (isNewState) {
      if (!droppedRef.current) {
        autoLayout && applyLayout();
      }
      droppedRef.current = false;
      changeStateAge(false);
    }
  }, [isNewState, autoLayout, applyLayout, changeStateAge]);

  // Add ref for tracking panning performance
  const isPanning = useRef(false);
  const lastPanTime = useRef(0);
  
  const { onConnect, onConnectEnd } = useConnectionOperations();
  const {
    handleSelectionDragStart,
    DetermineNodeClickFunction,
    handleSelectionEnd,
  } = useNodeSelection({
    nodes,
    isDragging,
  });
  const { DetermineEdgeClickFunction } = useEdgeSelect({
    nodes,
    edges: coloredVisibleEdges,
  });

  // Add this to get clearSelection and deleteSelected
  const { clearSelection, deleteSelected } = useSelect();

  const handleDelete = useCallback((_source: string) => {
    deleteSelected();
  }, [deleteSelected]);

  const handleClearSelection = useCallback(() => {
    clearSelection();
  }, [clearSelection]);

  const handlePanStart = useCallback(() => {
    isPanning.current = true;
    lastPanTime.current = Date.now();
  }, []);

  const handlePanEnd = useCallback(() => {
    isPanning.current = false;
  }, []);

  const handleNodeDragStart = useCallback((event: any, node: Node) => {
    onNodeDragStart(event, node as Node<any>, [node as Node<any>]);
  }, [onNodeDragStart]);

  const handleNodeDrag = useCallback((event: any, node: Node) => {
    onNodeDrag(event, node as Node<any>, [node as Node<any>]);
  }, [onNodeDrag]);

  const handleNodeDragStop = useCallback((event: any, node: Node) => {
    onNodeDragStop(event, node as Node<any>, [node as Node<any>]);
  }, [onNodeDragStop]);


  const { showBlockingNotification, updateBlockingNotification, completeBlockingNotification } = useNotifications();
  const [isFactorySystemReady, setIsFactorySystemReady] = useState(false);

  useEffect(() => {
    const initializeNodeTypes = async () => {
      try {
        const notificationId = showBlockingNotification(
          "🏭 Initializing Factory System",
          "Preparing your workspace..."
        );

        ensureEdgeTypesRegistered();
        await ensureNodeTypesRegistered();
        
        setTimeout(() => {
          completeBlockingNotification(notificationId, "Factory system ready!");
          setIsFactorySystemReady(true);
        }, 100);
      } catch (error) {
        console.error("❌ Failed to register node types:", error);
        setTimeout(() => setIsFactorySystemReady(true), 1000);
      }
    };
    
    initializeNodeTypes();
  }, []);

  return (
    <>
      <ReactFlow
        nodeTypes={memoizedNodeTypes}
        edgeTypes={memoizedEdgeTypes}
        defaultEdgeOptions={defaultEdgeOptions}
        nodes={isFactorySystemReady ? filteredNodes : []}
        onNodesDelete={isFactorySystemReady ? () => handleDelete("removeNodes") : undefined}
        onNodesChange={isFactorySystemReady ? onNodesChange : undefined}
        onNodeDragStart={isFactorySystemReady ? handleNodeDragStart : undefined}
        onNodeDrag={isFactorySystemReady ? handleNodeDrag : undefined}
        onNodeDragStop={isFactorySystemReady ? handleNodeDragStop : undefined}
        onNodeClick={isFactorySystemReady ? DetermineNodeClickFunction : undefined}
        onNodeDoubleClick={isFactorySystemReady ? DetermineNodeClickFunction : undefined}
        edges={isFactorySystemReady ? coloredVisibleEdges : []}
        onEdgesChange={isFactorySystemReady ? onEdgesChange : undefined}
        onEdgeClick={isFactorySystemReady ? DetermineEdgeClickFunction : undefined}
        onEdgeDoubleClick={isFactorySystemReady ? DetermineEdgeClickFunction : undefined}
        onEdgesDelete={isFactorySystemReady ? () => handleDelete("onEdgesDelete") : undefined}
        onConnect={isFactorySystemReady ? onConnect : undefined}
        onConnectEnd={isFactorySystemReady ? onConnectEnd : undefined}
        onDragOver={useCallback((event: React.DragEvent) => {
          event.preventDefault();
          event.dataTransfer.dropEffect = 'move';
        }, [])}
        onDrop={useCallback((event: React.DragEvent) => {
          event.preventDefault();
          const data = event.dataTransfer.getData('application/reactflow');
          if (!data) return;

          const { type, label, topicId } = JSON.parse(data);

          // screenToFlowPosition correctly converts screen coords → flow coords
          // accounting for pan offset and zoom level
          const position = screenToFlowPosition({
            x: event.clientX,
            y: event.clientY,
          });

          const newNode: Node<any> = {
            id: `dropped-${crypto.randomUUID().slice(0, 8)}`,
            type: type || 'default',
            position,
            data: { label, topicId },
          };

          droppedRef.current = true; // skip auto-layout for this state change
          addNode(newNode);
        }, [addNode, screenToFlowPosition])}
        nodesFocusable={isFactorySystemReady}
        nodesConnectable={isFactorySystemReady}
        elementsSelectable={isFactorySystemReady}
        selectionMode={SelectionMode.Partial}
        selectNodesOnDrag={isFactorySystemReady}
        onSelectionStart={isFactorySystemReady ? handleSelectionDragStart : undefined}
        onSelectionEnd={isFactorySystemReady ? handleSelectionEnd : undefined}
        selectionKeyCode="Control"
        deleteKeyCode={null}
        fitView
        zoomOnScroll={isFactorySystemReady}
        zoomOnPinch={isFactorySystemReady}
        minZoom={VIEWPORT_CONSTRAINTS.MIN_ZOOM}
        maxZoom={VIEWPORT_CONSTRAINTS.MAX_ZOOM}
        onMoveStart={isFactorySystemReady ? handlePanStart : undefined}
        onMoveEnd={isFactorySystemReady ? handlePanEnd : undefined}
        panOnScroll={false}
        onPaneClick={isFactorySystemReady ? handleClearSelection : undefined}
      >
        {children}
      </ReactFlow>
    </>
  );
})

export default Flow;
