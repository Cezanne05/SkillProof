export function BrandMark({
  variant = "light",
  className = "h-7 w-7",
}: {
  variant?: "light" | "dark";
  className?: string;
}) {
  const fill = variant === "light" ? "#FFFFFF" : "#0F1419";
  const accent = variant === "light" ? "#D8FF54" : "#0B74C8";

  return (
    <svg
      viewBox="0 0 36 36"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <path d="M4 26L11.5 9H18L10.5 26H4Z" fill={fill} />
      <path d="M13.5 26L21 9H27.5L20 26H13.5Z" fill={fill} fillOpacity="0.88" />
      <circle cx="28.5" cy="22.5" r="4.2" fill={accent} />
    </svg>
  );
}
