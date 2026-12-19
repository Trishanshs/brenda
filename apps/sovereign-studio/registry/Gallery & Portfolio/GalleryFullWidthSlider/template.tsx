<div aria-label="GalleryFullWidthSlider" className="w-full py-24 bg-black overflow-hidden relative group">
  <div className="flex gap-4 px-6 overflow-x-auto snap-x snap-mandatory hide-scrollbar">
    {[1,2,3,4].map(i => (
      <div key={i} className="min-w-[80vw] md:min-w-[60vw] aspect-[16/9] bg-gray-800 rounded-3xl snap-center flex-shrink-0 flex items-center justify-center border border-gray-700 relative overflow-hidden">
        <h2 className="text-4xl md:text-7xl font-black text-white/20 absolute">FEATURED WORK {i}</h2>
      </div>
    ))}
  </div>
  <div className="absolute top-1/2 left-8 w-12 h-12 bg-white/10 backdrop-blur rounded-full flex items-center justify-center text-white cursor-pointer hover:bg-white/30 transition -translate-y-1/2">&larr;</div>
  <div className="absolute top-1/2 right-8 w-12 h-12 bg-white/10 backdrop-blur rounded-full flex items-center justify-center text-white cursor-pointer hover:bg-white/30 transition -translate-y-1/2">&rarr;</div>
</div>