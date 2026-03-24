import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function fileTypeColor(ext: string): string {
  switch (ext.toLowerCase()) {
    case ".pdf":
      return "text-red-500";
    case ".xlsx":
    case ".csv":
      return "text-green-600";
    case ".pptx":
      return "text-orange-500";
    case ".docx":
      return "text-blue-500";
    default:
      return "text-gray-500";
  }
}
