/** @format */
import React, { useEffect, useState } from 'react';
import { Loader2, Plus, GripVertical } from 'lucide-react';
import { ragApi, type TopicData } from '@/services/apiClient';
import { Button } from '@/components/ui/button';
import { useNodeContext } from '../../Node/context/useNodeContext';
import { useEdgeContext } from '../../Edge/store/useEdgeContext';

interface FlowDocumentTopicsProps {
  docId: number;
}

export const FlowDocumentTopics: React.FC<FlowDocumentTopicsProps> = ({ docId }) => {
  const [topics, setTopics] = useState<TopicData[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { setEdges, edges } = useEdgeContext();
  const { addNode, nodes, setNodes } = useNodeContext();

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    (async () => {
      try {
        const data = await ragApi.getDocumentTopics(docId);
        if (!cancelled) setTopics(data);
      } catch (e) {
        if (!cancelled) setError('Failed to load topics');
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => { cancelled = true; };
  }, [docId]);

  const onAddTopic = (topic: TopicData) => {
    const newNode = {
      id: `topic-${topic.id}-${crypto.randomUUID().slice(0, 8)}`,
      type: 'topicnode',
      position: { x: Math.random() * 400, y: Math.random() * 400 },
      data: {
        label: topic.topic_name,
        topicId: topic.id,
      },
    };
    addNode(newNode);
  };

  const onAddAll = () => {
    const topicToNodeId = new Map<string, string>();
    const newNodes = topics.map((topic, index) => {
      const nodeId = `topic-${topic.id}-${crypto.randomUUID().slice(0, 8)}`;
      topicToNodeId.set(topic.topic_name, nodeId);
      return {
        id: nodeId,
        type: 'topicnode',
        position: { x: 100, y: index * 100 },
        data: {
          label: topic.topic_name,
          topicId: topic.id,
        },
      };
    });

    const newEdges: any[] = [];
    topics.forEach(topic => {
      const sourceId = topicToNodeId.get(topic.topic_name);
      if (sourceId && topic.connections_to) {
        topic.connections_to.forEach(targetName => {
          const targetId = topicToNodeId.get(targetName);
          if (targetId) {
            newEdges.push({
              id: `edge-${sourceId}-${targetId}-${crypto.randomUUID().slice(0, 4)}`,
              source: sourceId,
              target: targetId,
              type: 'default',
            });
          }
        });
      }
    });

    setNodes([...nodes, ...newNodes]);
    if (newEdges.length > 0) {
      setEdges([...edges, ...newEdges]);
    }
  };

  const onDragStart = (event: React.DragEvent, topic: TopicData) => {
    event.dataTransfer.setData('application/reactflow', JSON.stringify({
      type: 'topicnode',
      label: topic.topic_name,
      topicId: topic.id,
    }));
    event.dataTransfer.effectAllowed = 'move';
  };

  const filteredTopics = topics.filter(
    (topic: TopicData) => !nodes.some((node: any) => node.data?.topicId === topic.id)
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center py-6 text-muted-foreground gap-2 text-sm">
        <Loader2 className="w-4 h-4 animate-spin" />
        Fetching topics…
      </div>
    );
  }

  if (error) return <p className="text-xs text-destructive px-2">{error}</p>;

  if (filteredTopics.length === 0) {
    return (
      <div className="py-6 px-2 text-center">
        <p className="text-xs text-muted-foreground font-medium">
          {topics.length > 0 ? "All topics have been added!" : "No topics extracted yet."}
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between px-1 border-b pb-2 mb-1">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
          Extracted Topics ({filteredTopics.length})
        </h3>
        <Button 
          variant="ghost" 
          size="sm" 
          className="h-7 text-[10px] px-2 h-auto"
          onClick={onAddAll}
        >
          Add All
        </Button>
      </div>
      <div className="space-y-1 overflow-y-auto max-h-[400px] pr-1 scrollbar-thin">
        {filteredTopics.map((topic) => (
          <div 
            key={topic.id}
            draggable
            onDragStart={(e) => onDragStart(e, topic)}
            className="group flex items-center gap-2 p-2 rounded-md border bg-card hover:border-primary/50 transition-colors cursor-grab active:cursor-grabbing"
          >
            <GripVertical className="w-3 h-3 text-muted-foreground opacity-30 group-hover:opacity-100" />
            <div className="flex-1 min-w-0">
              <p className="text-sm font-medium truncate">{topic.topic_name}</p>
            </div>
            <Button
              variant="ghost"
              size="icon"
              className="h-6 w-6 opacity-0 group-hover:opacity-100"
              onClick={() => onAddTopic(topic)}
            >
              <Plus className="w-3 h-3" />
            </Button>
          </div>
        ))}
      </div>
      <p className="text-[10px] text-muted-foreground text-center italic mt-1">
        Drag topics onto the canvas
      </p>
    </div>
  );
};
