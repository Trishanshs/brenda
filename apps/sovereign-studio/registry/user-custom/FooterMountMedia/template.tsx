```jsx
<section className="relative">
  <style>
    {`
      @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;700&family=Playfair+Display:ital,wght@1,400&display=swap');
      .font-space-grotesk {
        font-family: 'Space Grotesk', sans-serif;
      }
    `}
  </style>
  <div className="bg-gradient-to-b from-black to-orange-500 absolute inset-0 z-0" style={{ backdropFilter: "blur(10px)" }}></div>
  <div className="flex flex-col items-center justify-center h-screen">
    <nav className="w-full max-w-md bg-white/20 p-4 fixed top-0 left-0 right-0 z-50 md:hidden">
      <ul className="space-y-3">
        <li><a href="#" className="text-white text-lg font-semibold">Home</a></li>
        <li><a href="#" className="text-white text-lg font-semibold">About us</a></li>
        <li><a href="#" className="text-white text-lg font-semibold">Partnership</a></li>
      </ul>
    </nav>
    <div className="relative">
      <div className="flex flex-col items-center justify-center h-screen md:flex-row md:items-start">
        <div className="w-full max-w-md bg-white/20 p-4 fixed top-0 left-0 right-0 z-50 hidden md:block">
          <ul className="space-y-3">
            <li><a href="#" className="text-white text-lg font-semibold">Home</a></li>
            <li><a href="#" className="text-white text-lg font-semibold">About us</a></li>
            <li><a href="#" className="text-white text-lg font-semibold">Partnership</a></li>
          </ul>
        </div>
        <header className="flex items-center justify-between w-full max-w-md bg-white/20 p-4 fixed top-0 left-0 right-0 z-50 md:hidden">
          <h1 className="text-6xl font-space-grotesk text-white">MOUNT Media</h1>
        </header>
        <div className="flex flex-col items-center justify-center w-full max-w-md bg-white/20 p-4 fixed top-0 left-0 right-0 z-50 md:flex-row md:items-start">
          <nav className="w-full max-w-md bg-white/20 p-4 fixed top-0 left-0 right-0 z-50 hidden md:block">
            <ul className="space-y-3">
              <li><a href="#" className="text-white text-lg font-semibold">Home</a></li>
              <li><a href="#" className="text-white text-lg font-semibold">About us</a></li>
              <li><a href="#" className="text-white text-lg font-semibold">Partnership</a></li>
            </ul>
          </nav>
          <div className="flex items-center justify-between w-full max-w-md bg-white/20 p-4 fixed top-0 left-0 right-0 z-50 md:flex-row md:items-start">
            <p className="text-sm text-gray-600">Address: Mount Media Limited 158, suite 3, Old Mint Street, Valetta, VLT 1616, Malta</p>
            <div className="flex items-center space-x-2">
              <a href="#" target="_blank" rel="noopener noreferrer"><img src="/path/to/twitter_logo.png" alt="Twitter Logo" className="h-4 w-4"/></a>
              <a href="#" target="_blank" rel="noopener noreferrer"><img src="/path/to/arrow_right.png" alt="Arrow Right" className="h-4 w-4"/></a>
              <a href="#" target="_blank" rel="noopener noreferrer"><img src="/path/to/hamburger_menu.png" alt="Hamburger Menu" className="h-4 w-4"/></a>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</section>
```