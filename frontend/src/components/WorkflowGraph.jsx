import { useState, useMemo, useEffect } from "react";
import {
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  Background,
  MiniMap,
  MarkerType,
  Handle,
  Position,
  BaseEdge,
  EdgeLabelRenderer,
  getSmoothStepPath,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Workflow,
  CheckCircle2,
  Clock,
  ZoomIn,
  ZoomOut,
  Maximize2,
  RotateCcw,
} from "lucide-react";
import { useTheme } from "../context/useTheme";
import { NODE_CONFIG, RELATIONSHIP_CONFIG } from "../config/graphConfig";

/**
 * Custom Provenance Node Component
 * Displays category badge, stage badge (Intermediate/Final), title, ID, and handles.
 */
function ProvenanceNode({ data, selected }) {
  const { node, config, isHighlighted, isEdgeHovered } = data;
  const type = node.type || "Agent";
  const properties = node.properties || {};
  const stage = properties.stage;
  const isIntermediate =
    stage === "Intermediate" ||
    String(node.id).toLowerCase().includes("intermediate");
  const isFinal =
    stage === "Final" || String(node.id).toLowerCase().includes("final");
  const Icon = config.icon || Workflow;

  const isSelected = selected || isEdgeHovered;

  return (
    <div
      className="provenance-node"
      style={{
        position: "relative",
        width: 240,
        padding: "12px 14px",
        borderRadius: "10px",
        background: "var(--graph-node, #111c2e)",
        border: `${isSelected ? "2px" : "1px"} solid ${
          isSelected ? "#38bdf8" : config.border
        }`,
        boxShadow: isSelected
          ? "0 0 16px rgba(56, 189, 248, 0.45)"
          : "0 2px 10px rgba(0, 0, 0, 0.15)",
        opacity: isHighlighted ? 1 : 0.35,
        cursor: "pointer",
        transition: "all 0.2s cubic-bezier(0.4, 0, 0.2, 1)",
        color: "var(--text, #f1f5f9)",
        boxSizing: "border-box",
      }}
    >
      {/* Target Handle on Left Edge */}
      <Handle
        type="target"
        position={Position.Left}
        style={{
          width: 10,
          height: 10,
          left: -6,
          background: config.border,
          border: "2px solid var(--panel, #0b1320)",
          borderRadius: "50%",
          zIndex: 2,
        }}
      />

      {/* Header Row: Category Badge + Stage/Status Pill */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: "6px",
          marginBottom: "8px",
        }}
      >
        <span
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: "4px",
            fontSize: "10px",
            fontWeight: 700,
            letterSpacing: "0.5px",
            textTransform: "uppercase",
            color: config.text,
            background: config.bg,
            padding: "3px 8px",
            borderRadius: "5px",
          }}
        >
          <Icon size={11} />
          {config.label || type}
        </span>

        {/* Intermediate / Final stage pill for Decision nodes */}
        {type === "Decision" && (isIntermediate || isFinal) && (
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: "3px",
              fontSize: "9px",
              fontWeight: 750,
              letterSpacing: "0.4px",
              textTransform: "uppercase",
              padding: "2px 6px",
              borderRadius: "4px",
              color: isFinal ? "#34d399" : "#fbbf24",
              background: isFinal
                ? "rgba(16, 185, 129, 0.18)"
                : "rgba(245, 158, 11, 0.18)",
              border: `1px solid ${
                isFinal ? "rgba(16, 185, 129, 0.4)" : "rgba(245, 158, 11, 0.4)"
              }`,
            }}
          >
            {isFinal ? <CheckCircle2 size={10} /> : <Clock size={10} />}
            {isFinal ? "Final" : "Intermediate"}
          </span>
        )}

        {type !== "Decision" && properties.status && (
          <span
            style={{
              fontSize: "9px",
              fontWeight: 600,
              color: "#94a3b8",
              background: "rgba(148, 163, 184, 0.12)",
              padding: "2px 6px",
              borderRadius: "4px",
            }}
          >
            {properties.status}
          </span>
        )}
      </div>

      {/* Primary Title / Name */}
      <div
        style={{
          fontSize: "12px",
          fontWeight: 700,
          lineHeight: "1.4",
          wordBreak: "break-word",
          overflowWrap: "anywhere",
          color: "var(--text, #f1f5f9)",
          marginBottom: "4px",
        }}
      >
        {properties.name || node.id}
      </div>

      {/* ID Subtitle */}
      <div
        style={{
          fontSize: "10px",
          color: "var(--muted, #94a3b8)",
          wordBreak: "break-all",
          fontFamily: "monospace",
          letterSpacing: "-0.2px",
        }}
      >
        ID:{" "}
        {node.id.length > 28
          ? `${node.id.slice(0, 14)}...${node.id.slice(-10)}`
          : node.id}
      </div>

      {/* Contextual Properties (e.g. Model or Tool ID) */}
      {properties.model && (
        <div
          style={{
            marginTop: "6px",
            fontSize: "9px",
            color: "var(--muted, #94a3b8)",
            background: "var(--panel-soft, rgba(255,255,255,0.04))",
            padding: "2px 6px",
            borderRadius: "4px",
            display: "inline-block",
          }}
        >
          model: <strong>{properties.model}</strong>
        </div>
      )}

      {/* Source Handle on Right Edge */}
      <Handle
        type="source"
        position={Position.Right}
        style={{
          width: 10,
          height: 10,
          right: -6,
          background: config.border,
          border: "2px solid var(--panel, #0b1320)",
          borderRadius: "50%",
          zIndex: 2,
        }}
      />
    </div>
  );
}

/**
 * Custom Provenance Edge Component
 * Orthogonal smoothstep routing with pill-background relationship labels and hover states.
 */
function ProvenanceEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition = Position.Right,
  targetPosition = Position.Left,
  style = {},
  markerEnd,
  label,
  data = {},
}) {
  const customCenterX = data.customCenterX;
  const [edgePath, defaultLabelX, defaultLabelY] = getSmoothStepPath({
    sourceX,
    sourceY,
    sourcePosition,
    targetX,
    targetY,
    targetPosition,
    borderRadius: 12,
    centerX: customCenterX,
  });

  const labelX =
    data.customLabelX !== undefined ? data.customLabelX : defaultLabelX;
  const labelY =
    data.customLabelY !== undefined ? data.customLabelY : defaultLabelY;
  const edgeColor = data.color || "#3b82f6";
  const isHighlighted = data.isHovered || data.isConnected;
  const theme = data.theme || "dark";

  return (
    <>
        <BaseEdge
        id={id}
        path={edgePath}
        style={{
          ...style,
          stroke: isHighlighted ? "#38bdf8" : edgeColor,
          strokeWidth: isHighlighted ? 3 : 2.2,
          transition: "stroke 0.2s ease, stroke-width 0.2s ease",
        }}
        markerEnd={markerEnd}
      />
      {label && (
        <EdgeLabelRenderer>
          <div
            style={{
              position: "absolute",
              transform: `translate(-50%, -50%) translate(${labelX}px,${labelY}px)`,
              pointerEvents: "all",
              cursor: "pointer",
              fontSize: "10.5px",
              fontWeight: 750,
              letterSpacing: "0.5px",
              textTransform: "uppercase",
              padding: "4px 9px",
              borderRadius: "6px",
              background: theme === "dark" ? "#0f172a" : "#ffffff",
              border: `1.5px solid ${isHighlighted ? "#38bdf8" : edgeColor}`,
              color: isHighlighted
                ? "#38bdf8"
                : theme === "dark"
                ? "#edf3fb"
                : "#0f172a",
              boxShadow: isHighlighted
                ? "0 0 14px rgba(56, 189, 248, 0.5)"
                : "0 2px 8px rgba(0,0,0,0.18)",
              transition: "all 0.2s ease",
              userSelect: "none",
              zIndex: 10,
              whiteSpace: "nowrap",
            }}
            className="nodrag nopan"
            onMouseEnter={data.onMouseEnter}
            onMouseLeave={data.onMouseLeave}
          >
            {label}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  );
}

// React Flow custom type definitions (must remain static references)
const nodeTypes = {
  provenanceNode: ProvenanceNode,
};

const edgeTypes = {
  provenanceEdge: ProvenanceEdge,
};

function GraphViewportControls({ nodeCount }) {
  const { zoomIn, zoomOut, fitView } = useReactFlow();

  useEffect(() => {
    const timer = setTimeout(() => {
      fitView({ padding: 0.18, duration: 250 });
    }, 60);
    return () => clearTimeout(timer);
  }, [nodeCount, fitView]);

  const btnStyle = {
    width: 32,
    height: 32,
    display: "grid",
    placeItems: "center",
    borderRadius: "6px",
    border: "1px solid var(--border)",
    background: "var(--panel)",
    color: "var(--text)",
    cursor: "pointer",
  };

  return (
    <div
      style={{
        position: "absolute",
        top: "14px",
        right: "14px",
        zIndex: 15,
        display: "flex",
        gap: "6px",
        padding: "5px",
        borderRadius: "9px",
        background: "var(--panel-soft)",
        border: "1px solid var(--border)",
        boxShadow: "0 4px 12px rgba(0, 0, 0, 0.2)",
      }}
    >
      <button
        type="button"
        style={btnStyle}
        onClick={() => zoomIn({ duration: 200 })}
        title="Zoom In"
        aria-label="Zoom In"
      >
        <ZoomIn size={15} />
      </button>
      <button
        type="button"
        style={btnStyle}
        onClick={() => zoomOut({ duration: 200 })}
        title="Zoom Out"
        aria-label="Zoom Out"
      >
        <ZoomOut size={15} />
      </button>
      <button
        type="button"
        style={btnStyle}
        onClick={() => fitView({ padding: 0.18, duration: 250 })}
        title="Fit Graph to Screen"
        aria-label="Fit Graph to Screen"
      >
        <Maximize2 size={15} />
      </button>
      <button
        type="button"
        style={btnStyle}
        onClick={() => fitView({ padding: 0.18, duration: 300 })}
        title="Reset View"
        aria-label="Reset View"
      >
        <RotateCcw size={15} />
      </button>
    </div>
  );
}

function WorkflowGraphInner({
  nodes = [],
  relationships = [],
  selectedNodeId = null,
  onSelectNode,
  searchQuery = "",
  height = "560px",
}) {
  const { theme } = useTheme();
  const [hoveredEdgeId, setHoveredEdgeId] = useState(null);

  const { flowNodes, flowEdges, presentNodeTypes, presentEdgeTypes } = useMemo(() => {
    // Hierarchical left-to-right tiers so multi-entity Neo4j graphs spread evenly across width
    const TYPE_TO_TIER = {
      UserRequest: 0,
      Workflow: 0,
      DataSource: 1,
      Dataset: 1,
      Agent: 2,
      Model: 2,
      Tool: 3,
      Evidence: 3,
      ProvenanceEvent: 4,
      Decision: 5,
    };

    const tierMap = {};
    nodes.forEach((n) => {
      const t = TYPE_TO_TIER[n.type] !== undefined ? TYPE_TO_TIER[n.type] : 6;
      if (!tierMap[t]) tierMap[t] = [];
      tierMap[t].push(n);
    });

    // Sort Decisions: Intermediate first (top), Final second (bottom)
    if (tierMap[5]) {
      tierMap[5].sort((a, b) => {
        const aInter =
          String(a.properties?.stage || "").toLowerCase().includes("intermediate") ||
          String(a.id || "").toLowerCase().includes("intermediate");
        const bInter =
          String(b.properties?.stage || "").toLowerCase().includes("intermediate") ||
          String(b.id || "").toLowerCase().includes("intermediate");
        if (aInter && !bInter) return -1;
        if (!aInter && bInter) return 1;
        return 0;
      });
    }

    // Sort ProvenanceEvents sequentially
    if (tierMap[4]) {
      tierMap[4].sort((a, b) => (a.properties?.sequence || 0) - (b.properties?.sequence || 0));
    }

    // Compress active tiers so no empty horizontal columns leave dead space
    const activeTiers = Object.keys(tierMap)
      .map(Number)
      .sort((a, b) => a - b);

    const nodePositions = {};
    const CENTER_Y = 230;
    const Y_SPACING = 155;
    const X_SPACING = 340;
    let currentX = 40;

    activeTiers.forEach((tierKey) => {
      const list = tierMap[tierKey];
      // If a tier has > 4 nodes (e.g. 8 ProvenanceEvents), split cleanly into 2 sub-columns to avoid narrow vertical stacking
      const colsNeeded = list.length > 4 ? 2 : 1;
      const rowsPerCol = Math.ceil(list.length / colsNeeded);

      list.forEach((n, idx) => {
        const subCol = Math.floor(idx / rowsPerCol);
        const rowInCol = idx % rowsPerCol;
        const colItemCount =
          subCol === colsNeeded - 1 ? list.length - subCol * rowsPerCol : rowsPerCol;
        const startY = CENTER_Y - ((colItemCount - 1) * Y_SPACING) / 2;
        nodePositions[n.id] = {
          x: currentX + subCol * 280,
          y: startY + rowInCol * Y_SPACING,
        };
      });

      currentX += colsNeeded === 2 ? X_SPACING + 260 : X_SPACING;
    });

    const matchesQuery = (node) => {
      if (!searchQuery) return true;
      const q = searchQuery.toLowerCase();
      const idMatch = String(node.id || "").toLowerCase().includes(q);
      const typeMatch = String(node.type || "").toLowerCase().includes(q);
      const propMatch = JSON.stringify(node.properties || {})
        .toLowerCase()
        .includes(q);
      return idMatch || typeMatch || propMatch;
    };

    // Determine nodes connected to hovered edge
    const hoveredEdge = relationships.find(
      (rel, index) =>
        `edge-${index}-${rel.source}-${rel.target}` === hoveredEdgeId
    );
    const hoveredSourceId = hoveredEdge ? String(hoveredEdge.source) : null;
    const hoveredTargetId = hoveredEdge ? String(hoveredEdge.target) : null;

    const seenNodeTypes = new Set();
    const formattedNodes = nodes.map((node) => {
      const type = node.type || "Agent";
      seenNodeTypes.add(type);
      const config = NODE_CONFIG[type] || {
        border: "#64748b",
        bg: "rgba(100, 116, 139, 0.12)",
        text: "#94a3b8",
        badge: "#475569",
        icon: Workflow,
        label: type,
      };

      const pos = nodePositions[node.id] || { x: 40, y: CENTER_Y };
      const isSelected = String(node.id) === String(selectedNodeId);
      const isHighlighted = matchesQuery(node);
      const isEdgeHovered =
        String(node.id) === hoveredSourceId ||
        String(node.id) === hoveredTargetId;

      return {
        id: String(node.id),
        type: "provenanceNode",
        position: pos,
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        selected: isSelected,
        data: {
          node,
          config,
          isHighlighted,
          isEdgeHovered,
          rawNode: node,
        },
      };
    });

    // Track corridor counts to stagger overlapping edge labels cleanly
    const pairBucketCount = {};
    const seenEdgeTypes = new Set();

    const formattedEdges = relationships.map((rel, index) => {
      const edgeId = `edge-${index}-${rel.source}-${rel.target}`;
      seenEdgeTypes.add(rel.type);
      const relConfig =
        RELATIONSHIP_CONFIG[rel.type] || {
          color: "#5799ed",
          label: rel.type,
        };

      const isConnectedToSelected =
        selectedNodeId &&
        (String(rel.source) === String(selectedNodeId) ||
          String(rel.target) === String(selectedNodeId));
      const isHovered = edgeId === hoveredEdgeId;
      const isHighlighted = isConnectedToSelected || isHovered;

      const sPos = nodePositions[rel.source];
      const tPos = nodePositions[rel.target];
      const bucketKey = `${Math.round((sPos?.x || 0) / 100)}-${Math.round((tPos?.x || 0) / 100)}`;
      const bucketIdx = pairBucketCount[bucketKey] || 0;
      pairBucketCount[bucketKey] = bucketIdx + 1;

      let customCenterX = undefined;
      let customLabelX = undefined;
      let customLabelY = undefined;

      if (sPos && tPos) {
        const dx = tPos.x - sPos.x;
        // Stagger mid-x slightly for parallel edges so labels never pile on top of each other
        if (Math.abs(dx) > 40) {
          customCenterX = sPos.x + 240 + (dx - 240) * 0.5 + ((bucketIdx % 3) - 1) * 28;
        }
        if (dx > 400) {
          customLabelX = sPos.x + 240 + (dx - 240) * 0.45;
          customLabelY = (sPos.y + tPos.y) / 2 + 35 + ((bucketIdx % 3) - 1) * 24;
        } else if (bucketIdx > 0) {
          customLabelY = (sPos.y + tPos.y) / 2 + 40 + (bucketIdx % 3) * 22;
        }
      }

      // Hide dense FOLLOWED_BY text labels unless hovered to prevent clutter on large event chains
      const displayLabel =
        rel.type === "FOLLOWED_BY" && !isHighlighted ? "" : rel.type;

      return {
        id: edgeId,
        source: String(rel.source),
        target: String(rel.target),
        type: "provenanceEdge",
        sourcePosition: Position.Right,
        targetPosition: Position.Left,
        label: displayLabel,
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: isHighlighted ? "#38bdf8" : relConfig.color,
          width: 20,
          height: 20,
        },
        data: {
          color: relConfig.color,
          theme,
          isHovered,
          isConnected: isConnectedToSelected,
          customCenterX,
          customLabelX,
          customLabelY,
          onMouseEnter: () => setHoveredEdgeId(edgeId),
          onMouseLeave: () => setHoveredEdgeId(null),
        },
      };
    });

    return {
      flowNodes: formattedNodes,
      flowEdges: formattedEdges,
      presentNodeTypes: Array.from(seenNodeTypes),
      presentEdgeTypes: Array.from(seenEdgeTypes),
    };
  }, [nodes, relationships, selectedNodeId, searchQuery, hoveredEdgeId, theme]);

  const handleNodeClick = (_, flowNode) => {
    if (onSelectNode) {
      onSelectNode(flowNode.data.rawNode);
    }
  };

  const handlePaneClick = () => {
    if (onSelectNode) {
      onSelectNode(null);
    }
  };

  const legendNodeEntries =
    presentNodeTypes.length > 0
      ? presentNodeTypes.map((t) => [t, NODE_CONFIG[t] || { border: "#64748b", label: t }])
      : Object.entries(NODE_CONFIG).slice(0, 4);

  const legendEdgeEntries =
    presentEdgeTypes.length > 0
      ? presentEdgeTypes.map((t) => [t, RELATIONSHIP_CONFIG[t] || { color: "#5799ed", label: t }])
      : Object.entries(RELATIONSHIP_CONFIG).slice(0, 4);

  return (
    <div
      className="graph-canvas-wrapper"
      style={{
        position: "relative",
        height,
        width: "100%",
        borderRadius: "14px",
        overflow: "hidden",
        border: "1px solid var(--border)",
        background: "var(--panel)",
      }}
    >
      {nodes.length === 0 ? (
        <div
          style={{
            position: "absolute",
            inset: 0,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            color: "var(--muted)",
            zIndex: 10,
            background: "var(--panel)",
            padding: "20px",
            textAlign: "center",
          }}
        >
          <Workflow
            size={40}
            style={{
              marginBottom: "12px",
              opacity: 0.35,
              color: "var(--accent)",
            }}
          />
          <strong style={{ color: "var(--text)", fontSize: "15px" }}>
            No Provenance Graph Records
          </strong>
          <p
            style={{
              fontSize: "13px",
              marginTop: "4px",
              maxWidth: "420px",
            }}
          >
            Execute an AI workflow or ingest agent execution logs to visualize
            directed provenance relationships.
          </p>
        </div>
      ) : null}

      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        nodeTypes={nodeTypes}
        edgeTypes={edgeTypes}
        onNodeClick={handleNodeClick}
        onPaneClick={handlePaneClick}
        onEdgeMouseEnter={(_, edge) => setHoveredEdgeId(edge.id)}
        onEdgeMouseLeave={() => setHoveredEdgeId(null)}
        fitView
        fitViewOptions={{ padding: 0.18 }}
        minZoom={0.2}
        maxZoom={2.5}
        nodesDraggable
        nodesConnectable={false}
        elementsSelectable
        proOptions={{ hideAttribution: true }}
      >
        <Background
          color={theme === "dark" ? "#29384c" : "#dce4ef"}
          gap={24}
          size={1.5}
        />
        <GraphViewportControls nodeCount={nodes.length} />
        <MiniMap
          nodeColor={(node) => {
            const raw = nodes.find((n) => String(n.id) === node.id);
            const type = raw?.type;
            return NODE_CONFIG[type]?.border || "#5799ed";
          }}
          maskColor={
            theme === "dark" ? "rgba(9,17,31,.8)" : "rgba(230,237,246,.8)"
          }
          style={{
            position: "absolute",
            bottom: "14px",
            right: "14px",
            width: 160,
            height: 98,
            background: "var(--panel)",
            borderRadius: "8px",
            border: "1px solid var(--border)",
            boxShadow: "0 4px 12px rgba(0,0,0,0.15)",
          }}
        />
      </ReactFlow>

      {/* Legend overlay: active node categories + relationship types */}
      <div
        className="graph-legend-overlay"
        style={{
          position: "absolute",
          bottom: "14px",
          left: "14px",
          display: "flex",
          flexWrap: "wrap",
          gap: "12px",
          background: "var(--panel)",
          border: "1px solid var(--border)",
          padding: "8px 14px",
          borderRadius: "10px",
          fontSize: "11px",
          zIndex: 10,
          boxShadow: "0 2px 12px rgba(0,0,0,0.12)",
          maxWidth: "calc(100% - 200px)",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
          <span style={{ fontWeight: 700, color: "var(--subtle)" }}>Nodes:</span>
          {legendNodeEntries.map(([type, cfg]) => (
            <span
              key={type}
              style={{ display: "flex", alignItems: "center", gap: "5px" }}
            >
              <span
                style={{
                  width: 9,
                  height: 9,
                  borderRadius: "50%",
                  background: cfg.border,
                  display: "inline-block",
                }}
              />
              <span style={{ color: "var(--muted)", fontWeight: 550 }}>
                {cfg.label}
              </span>
            </span>
          ))}
        </div>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: "8px",
            flexWrap: "wrap",
            borderLeft: "1px solid var(--border)",
            paddingLeft: "10px",
          }}
        >
          <span style={{ fontWeight: 700, color: "var(--subtle)" }}>
            Edges:
          </span>
          {legendEdgeEntries.map(([key, cfg]) => (
            <span
              key={key}
              style={{ display: "flex", alignItems: "center", gap: "5px" }}
            >
              <span
                style={{
                  width: 12,
                  height: 2.5,
                  background: cfg.color,
                  display: "inline-block",
                  borderRadius: "2px",
                }}
              />
              <span
                style={{
                  color: "var(--muted)",
                  fontWeight: 550,
                  fontSize: "10px",
                }}
              >
                {cfg.label}
              </span>
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function WorkflowGraph(props) {
  return (
    <ReactFlowProvider>
      <WorkflowGraphInner {...props} />
    </ReactFlowProvider>
  );
}
