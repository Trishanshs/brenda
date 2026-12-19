<div aria-label="GalleryUniformGrid" className="w-full py-24 bg-gray-50 dark:bg-gray-900">
  <div className="max-w-7xl mx-auto px-6 lg:px-8">
    <div className="grid grid-cols-3 max-lg:grid-cols-2 max-md:grid-cols-1 gap-8">
      {[1,2,3,4,5,6].map(i => (
        <div key={i} className="aspect-square bg-gray-200 dark:bg-gray-800 rounded-2xl overflow-hidden relative group shadow-sm">
          <div className="absolute inset-0 bg-gradient-to-t from-black/80 via-black/20 to-transparent opacity-0 group-hover:opacity-100 transition-all duration-300"></div>
          <div className="absolute bottom-0 left-0 p-6 translate-y-4 opacity-0 group-hover:translate-y-0 group-hover:opacity-100 transition-all duration-300">
            <h3 className="text-white font-bold text-xl">Collection {i}</h3>
            <p className="text-gray-300 text-sm mt-1">View Gallery &rarr;</p>
          </div>
        </div>
      ))}
    </div>
  </div>
</div>