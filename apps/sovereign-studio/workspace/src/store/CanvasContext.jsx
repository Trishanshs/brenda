import React, { createContext, useContext, useReducer } from 'react';

const initialState = {
  selectionState: {
    selectedId: null,
    selectedType: null, // 'image', 'text', 'shape', null
  },
  canvasState: {
    format: 'Post · 1080×1080',
    width: 1080,
    height: 1080,
    zoom: 100,
    showGrid: true,
    showRulers: false,
    showSnap: true,
  },
  elementsState: [], // Array of objects: { id, type, x, y, width, height, ...props }
  aiState: {
    status: 'ready', // 'ready', 'processing', 'offline'
  }
};

function canvasReducer(state, action) {
  switch (action.type) {
    case 'SET_SELECTION':
      return {
        ...state,
        selectionState: {
          selectedId: action.payload.id,
          selectedType: action.payload.type,
        }
      };
    case 'SET_CANVAS_PROPERTY':
      return {
        ...state,
        canvasState: {
          ...state.canvasState,
          ...action.payload
        }
      };
    case 'ADD_ELEMENT':
      return {
        ...state,
        elementsState: [...state.elementsState, action.payload]
      };
    case 'UPDATE_ELEMENT':
      return {
        ...state,
        elementsState: state.elementsState.map(el => 
          el.id === action.payload.id ? { ...el, ...action.payload.updates } : el
        )
      };
    case 'SET_AI_STATUS':
      return {
        ...state,
        aiState: {
          ...state.aiState,
          status: action.payload
        }
      };
    default:
      return state;
  }
}

const CanvasContext = createContext();

export function CanvasProvider({ children }) {
  const [state, dispatch] = useReducer(canvasReducer, initialState);
  return (
    <CanvasContext.Provider value={{ state, dispatch }}>
      {children}
    </CanvasContext.Provider>
  );
}

export function useCanvas() {
  return useContext(CanvasContext);
}
