<div aria-label="GalleryMasonry" className="w-full py-24 bg-white dark:bg-gray-950">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="mb-12 text-center">
      <h2 className="text-3xl font-bold text-gray-900 dark:text-white sm:text-4xl">Our Work</h2>
    </div>
    <div className="columns-1 sm:columns-2 lg:columns-3 gap-4 space-y-4">
      {[64, 80, 48, 96, 56, 72].map((h, i) => (
        <div key={i} className={`w-full bg-gray-200 dark:bg-gray-800 rounded-2xl break-inside-avoid overflow-hidden relative group h-${h}`}>
          <div className="absolute inset-0 bg-black/60 opacity-0 group-hover:opacity-100 transition-opacity duration-300 flex items-center justify-center">
            <span className="text-white font-bold text-lg">Project {i+1}</span>
          </div>
        </div>
      ))}
    </div>
  </div>
</div>